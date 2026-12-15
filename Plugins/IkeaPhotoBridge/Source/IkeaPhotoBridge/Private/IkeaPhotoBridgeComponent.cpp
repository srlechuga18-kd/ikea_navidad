#include "IkeaPhotoBridgeComponent.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#include "IWebSocket.h"
#include "WebSocketsModule.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonReader.h"
#include "Async/Async.h"

UIkeaPhotoBridgeComponent::UIkeaPhotoBridgeComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickInterval = 1.f;
}
void UIkeaPhotoBridgeComponent::BeginPlay()
{
    Super::BeginPlay();
    // 15 dic: IP/token del touch desde "ikea_led.json" (junto al ejecutable), para cambiarlos sin recompilar.
    // Si no hay archivo o falta un campo, se quedan los valores del Blueprint.
    const TArray<FString> Carpetas = { FPaths::RootDir(), FPaths::ProjectDir(), FPaths::LaunchDir(), FPaths::ProjectSavedDir(), FPaths::Combine(FPaths::ProjectContentDir(), TEXT("ConfigLED")) };
    for (const FString& C : Carpetas)
    {
        const FString Ruta = FPaths::ConvertRelativePathToFull(FPaths::Combine(C, TEXT("ikea_led.json")));
        FString Texto; TSharedPtr<FJsonObject> J;
        if (FPaths::FileExists(Ruta) && FFileHelper::LoadFileToString(Texto, *Ruta)
            && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texto), J) && J.IsValid())
        {
            FString Url, Tok;
            if (J->TryGetStringField(TEXT("url"), Url) && !Url.IsEmpty()) ServerUrl = Url;
            if (J->TryGetStringField(TEXT("token"), Tok) && !Tok.IsEmpty()) Token = Tok;
            UE_LOG(LogTemp, Log, TEXT("[IKEA] Bridge: config de %s (url %s)"), *Ruta, *ServerUrl);
            break;
        }
    }
    Connect();
}
void UIkeaPhotoBridgeComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    if (!bStopping && (!Socket.IsValid() || !Socket->IsConnected()) && FPlatformTime::Seconds() >= NextConnectAt) Connect();
}
void UIkeaPhotoBridgeComponent::ReleaseSocket()
{
    if (!Socket.IsValid()) return;
    Socket->OnConnected().RemoveAll(this);
    Socket->OnMessage().RemoveAll(this);
    Socket->OnConnectionError().RemoveAll(this);
    Socket->OnClosed().RemoveAll(this);
    Socket->Close(); Socket.Reset();
}
void UIkeaPhotoBridgeComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    bStopping = true; ReleaseSocket(); Super::EndPlay(Reason);
}
void UIkeaPhotoBridgeComponent::Connect()
{
    if (bStopping) return;
    NextConnectAt = FPlatformTime::Seconds() + 5.0;
    ReleaseSocket();
    ++ConnectionGeneration; bAuthenticated = false;
    Socket = FWebSocketsModule::Get().CreateWebSocket(ServerUrl);
    Socket->OnConnected().AddUObject(this, &UIkeaPhotoBridgeComponent::HandleConnected);
    Socket->OnMessage().AddUObject(this, &UIkeaPhotoBridgeComponent::HandleMessage);
    Socket->OnConnectionError().AddUObject(this, &UIkeaPhotoBridgeComponent::HandleError);
    Socket->OnClosed().AddUObject(this, &UIkeaPhotoBridgeComponent::HandleClosed);
    Socket->Connect();
}
void UIkeaPhotoBridgeComponent::SendObject(const TSharedRef<FJsonObject>& Object)
{
    if (!Socket.IsValid() || !Socket->IsConnected()) return;
    FString Text;
    const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&Text);
    FJsonSerializer::Serialize(Object, Writer); Socket->Send(Text);
}
void UIkeaPhotoBridgeComponent::HandleConnected()
{
    LastSequence = -1; LastAnswers.Empty();
    TSharedRef<FJsonObject> Hello = MakeShared<FJsonObject>();
    Hello->SetStringField(TEXT("type"), TEXT("hello")); Hello->SetNumberField(TEXT("version"), 1);
    Hello->SetStringField(TEXT("role"), TEXT("unreal")); Hello->SetStringField(TEXT("token"), Token);
    SendObject(Hello);
}
void UIkeaPhotoBridgeComponent::HandleError(const FString& Error)
{
    UE_LOG(LogTemp, Warning, TEXT("IKEA bridge: %s"), *Error); OnConnectionChanged.Broadcast(false);
}
void UIkeaPhotoBridgeComponent::HandleClosed(int32 StatusCode, const FString& Reason, bool bWasClean)
{
    OnConnectionChanged.Broadcast(false);
}
void UIkeaPhotoBridgeComponent::HandleMessage(const FString& Message)
{
    // Blueprint changes always run on the game thread.
    TWeakObjectPtr<UIkeaPhotoBridgeComponent> WeakThis(this);
    const uint32 Generation = ConnectionGeneration;
    AsyncTask(ENamedThreads::GameThread, [WeakThis, Message, Generation]() {
        if (WeakThis.IsValid() && !WeakThis->bStopping && WeakThis->ConnectionGeneration == Generation) WeakThis->ApplyMessage(Message);
    });
}
void UIkeaPhotoBridgeComponent::ApplyMessage(const FString& Message)
{
    TSharedPtr<FJsonObject> Root;
    if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Message), Root) || !Root.IsValid()) return;
    FString Protocol, Type, RunId;
    double Version = 0, Sequence = 0;
    if (!Root->TryGetStringField(TEXT("protocol"), Protocol) || Protocol != TEXT("ikea.photo-opportunity")) return;
    if (!Root->TryGetNumberField(TEXT("version"), Version) || Version != 1) return;
    Root->TryGetStringField(TEXT("type"), Type); Root->TryGetStringField(TEXT("runId"), RunId);
    if (!Root->TryGetNumberField(TEXT("sequence"), Sequence)) return;
    if (RunId == LastRunId && Sequence <= LastSequence) return;
    const TSharedPtr<FJsonObject>* StatePtr = nullptr;
    if (!Root->TryGetObjectField(TEXT("state"), StatePtr) || !StatePtr || !StatePtr->IsValid()) return;
    const TSharedPtr<FJsonObject>& State = *StatePtr;
    if (!bAuthenticated) { bAuthenticated = true; OnConnectionChanged.Broadcast(true); }
    FString SessionId, Screen;
    State->TryGetStringField(TEXT("sessionId"), SessionId); State->TryGetStringField(TEXT("screen"), Screen);
    if (SessionId != CurrentSessionId || RunId != LastRunId) {
        LastAnswers.Empty(); OnSessionReset.Broadcast();
    }
    LastRunId = RunId; LastSequence = Sequence; CurrentSessionId = SessionId; CurrentScreen = Screen;
    double Revision = 0, Countdown = -1;
    State->TryGetNumberField(TEXT("quizRevision"), Revision); State->TryGetNumberField(TEXT("countdown"), Countdown);
    CurrentQuizRevision = static_cast<int32>(Revision);
    const TArray<TSharedPtr<FJsonValue>>* Answers = nullptr;
    if (State->TryGetArrayField(TEXT("answers"), Answers)) for (const auto& Value : *Answers) {
        const TSharedPtr<FJsonObject> Answer = Value->AsObject(); if (!Answer.IsValid()) continue;
        FString QuestionId, OptionId; double QuestionIndex = 0, OptionIndex = 0;
        if (!Answer->TryGetStringField(TEXT("questionId"), QuestionId) || !Answer->TryGetStringField(TEXT("optionId"), OptionId)) continue;
        Answer->TryGetNumberField(TEXT("questionIndex"), QuestionIndex); Answer->TryGetNumberField(TEXT("optionIndex"), OptionIndex);
        if (!LastAnswers.Contains(QuestionId) || LastAnswers[QuestionId] != OptionId) {
            LastAnswers.Add(QuestionId, OptionId);
            OnAnswerChanged.Broadcast(QuestionId, OptionId, static_cast<int32>(QuestionIndex), static_cast<int32>(OptionIndex), Type == TEXT("state.snapshot"));
        }
    }
    OnState.Broadcast(CurrentScreen, CurrentSessionId, CurrentQuizRevision, static_cast<int32>(Countdown), Type, Message);
    if (bAutoReadyForSmokeTest && CurrentScreen == TEXT("scene.building") && Type != TEXT("scene.ready")) MarkSceneReady();
}
void UIkeaPhotoBridgeComponent::MarkSceneReady()
{
    if (CurrentScreen != TEXT("scene.building") || CurrentSessionId.IsEmpty()) return;
    TSharedRef<FJsonObject> Msg = MakeShared<FJsonObject>();
    Msg->SetStringField(TEXT("type"), TEXT("scene.ready")); Msg->SetStringField(TEXT("sessionId"), CurrentSessionId);
    Msg->SetNumberField(TEXT("quizRevision"), CurrentQuizRevision); SendObject(Msg);
}
void UIkeaPhotoBridgeComponent::RequestState()
{
    TSharedRef<FJsonObject> Msg = MakeShared<FJsonObject>(); Msg->SetStringField(TEXT("type"), TEXT("state.request")); SendObject(Msg);
}
