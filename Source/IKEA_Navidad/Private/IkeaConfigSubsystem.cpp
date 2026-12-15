#include "IkeaConfigSubsystem.h"
#include "GameFramework/GameUserSettings.h"
#include "Engine/Engine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/PlatformFileManager.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UObject/UObjectGlobals.h"

FString UIkeaConfigSubsystem::BuscarArchivoConfig()
{
	// Windows empaquetado: RootDir = la carpeta donde esta el .exe. Mac: dentro del .app (Contents/UE/).
	const TArray<FString> Carpetas = { FPaths::RootDir(), FPaths::ProjectDir(), FPaths::LaunchDir(), FPaths::ProjectSavedDir(), FPaths::Combine(FPaths::ProjectContentDir(), TEXT("ConfigLED")) };
	for (const FString& C : Carpetas)
	{
		const FString Ruta = FPaths::ConvertRelativePathToFull(FPaths::Combine(C, TEXT("ikea_led.json")));
		if (FPaths::FileExists(Ruta))
		{
			return Ruta;
		}
	}
	return FString();
}

void UIkeaConfigSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	ArchivoConfig = BuscarArchivoConfig();
	// La ventana todavia no existe aqui: se aplica cuando se carga el primer mapa.
	Handle = FCoreUObjectDelegates::PostLoadMapWithWorld.AddUObject(this, &UIkeaConfigSubsystem::AplicarAlCargarMapa);
}

void UIkeaConfigSubsystem::Deinitialize()
{
	FCoreUObjectDelegates::PostLoadMapWithWorld.Remove(Handle);
	Super::Deinitialize();
}

void UIkeaConfigSubsystem::AplicarAlCargarMapa(UWorld* World)
{
	if (bAplicado || GIsEditor)
	{
		return;   // en el editor no tocamos tu ventana ni tu calidad
	}
	bAplicado = true;

	// Valores por default (si no hay archivo o le falta un campo)
	int32 Ancho = 2048, Alto = 1280, Calidad = 4, Fps = 60;
	FString Modo = TEXT("ventana_completa");
	bool bVsync = true, bMensajes = false;

	TSharedPtr<FJsonObject> J;
	FString Texto;
	if (!ArchivoConfig.IsEmpty() && FFileHelper::LoadFileToString(Texto, *ArchivoConfig)
		&& FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texto), J) && J.IsValid())
	{
		J->TryGetNumberField(TEXT("ancho"), Ancho);
		J->TryGetNumberField(TEXT("alto"), Alto);
		J->TryGetNumberField(TEXT("calidad"), Calidad);
		J->TryGetNumberField(TEXT("fps"), Fps);
		J->TryGetStringField(TEXT("modo"), Modo);
		J->TryGetBoolField(TEXT("vsync"), bVsync);
		J->TryGetBoolField(TEXT("mensajes_debug"), bMensajes);
		UE_LOG(LogTemp, Log, TEXT("[IKEA] Config leida de %s"), *ArchivoConfig);
	}
	else
	{
		UE_LOG(LogTemp, Warning, TEXT("[IKEA] No hay ikea_led.json (o no se pudo leer): uso los valores por default"));
	}

	if (UGameUserSettings* S = GEngine ? GEngine->GetGameUserSettings() : nullptr)
	{
		// Calidad: 0 bajo ... 3 Epic, 4 Cinematic (todo al maximo, resolucion interna al 100 %)
		S->SetOverallScalabilityLevel(FMath::Clamp(Calidad, 0, 4));
		S->SetResolutionScaleNormalized(1.f);
		S->SetScreenResolution(FIntPoint(Ancho, Alto));
		const EWindowMode::Type M = Modo == TEXT("completa") ? EWindowMode::Fullscreen
			: (Modo == TEXT("ventana") ? EWindowMode::Windowed : EWindowMode::WindowedFullscreen);
		S->SetFullscreenMode(M);
		S->SetVSyncEnabled(bVsync);
		S->SetFrameRateLimit(static_cast<float>(Fps));
		S->ApplySettings(false);
		UE_LOG(LogTemp, Log, TEXT("[IKEA] Pantalla %dx%d modo %s, calidad %d, vsync %d, fps %d"), Ancho, Alto, *Modo, Calidad, bVsync, Fps);
	}
	if (GEngine)
	{
		GEngine->bEnableOnScreenDebugMessages = bMensajes;   // los Print String en pantalla
	}
}
