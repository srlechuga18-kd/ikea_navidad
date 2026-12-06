#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "IkeaPhotoBridgeComponent.generated.h"

class IWebSocket;
DECLARE_DYNAMIC_MULTICAST_DELEGATE_SixParams(FIkeaStateEvent, const FString&, Screen, const FString&, SessionId, int32, QuizRevision, int32, Countdown, const FString&, EventType, const FString&, Json);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_FiveParams(FIkeaAnswerEvent, const FString&, QuestionId, const FString&, OptionId, int32, QuestionIndex, int32, OptionIndex, bool, RestoringSnapshot);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FIkeaConnectionEvent, bool, Connected);
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FIkeaResetEvent);

UCLASS(ClassGroup=(IKEA), meta=(BlueprintSpawnableComponent))
class IKEAPHOTOBRIDGE_API UIkeaPhotoBridgeComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UIkeaPhotoBridgeComponent();
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="IKEA|Connection") FString ServerUrl = TEXT("ws://127.0.0.1:8787");
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="IKEA|Connection") FString Token;
    // Test shortcut only. Disable when the Blueprint confirms the actual animation.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="IKEA|Testing") bool bAutoReadyForSmokeTest = false;
    UPROPERTY(BlueprintAssignable, Category="IKEA") FIkeaStateEvent OnState;
    UPROPERTY(BlueprintAssignable, Category="IKEA") FIkeaAnswerEvent OnAnswerChanged;
    UPROPERTY(BlueprintAssignable, Category="IKEA") FIkeaConnectionEvent OnConnectionChanged;
    UPROPERTY(BlueprintAssignable, Category="IKEA") FIkeaResetEvent OnSessionReset;
    UPROPERTY(BlueprintReadOnly, Category="IKEA") FString CurrentSessionId;
    UPROPERTY(BlueprintReadOnly, Category="IKEA") FString CurrentScreen;
    UPROPERTY(BlueprintReadOnly, Category="IKEA") int32 CurrentQuizRevision = 0;
    UFUNCTION(BlueprintCallable, Category="IKEA") void Connect();
    UFUNCTION(BlueprintCallable, Category="IKEA") void MarkSceneReady();
    UFUNCTION(BlueprintCallable, Category="IKEA") void RequestState();
protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
private:
    TSharedPtr<IWebSocket> Socket;
    TMap<FString,FString> LastAnswers;
    FString LastRunId;
    double LastSequence = -1;
    double NextConnectAt = 0;
    bool bStopping = false;
    bool bAuthenticated = false;
    uint32 ConnectionGeneration = 0;
    void ReleaseSocket();
    void HandleConnected();
    void HandleMessage(const FString& Message);
    void HandleError(const FString& Error);
    void HandleClosed(int32 StatusCode, const FString& Reason, bool bWasClean);
    void ApplyMessage(const FString& Message);
    void SendObject(const TSharedRef<class FJsonObject>& Object);
};
