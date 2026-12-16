#include "IkeaConfigSubsystem.h"
#include "GameFramework/GameUserSettings.h"
#include "Engine/Engine.h"
#include "UObject/UObjectGlobals.h"

// Valores del build (cambiar aqui y recompilar)
static constexpr int32 ANCHO = 2048;
static constexpr int32 ALTO = 1280;
static constexpr int32 CALIDAD = 4;          // 0 bajo ... 3 Epic, 4 Cinematic
static constexpr float FPS = 60.f;
static const EWindowMode::Type MODO = EWindowMode::WindowedFullscreen;   // pantalla completa sin bordes

void UIkeaConfigSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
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

	if (UGameUserSettings* S = GEngine ? GEngine->GetGameUserSettings() : nullptr)
	{
		S->SetOverallScalabilityLevel(CALIDAD);
		S->SetResolutionScaleNormalized(1.f);
		S->SetScreenResolution(FIntPoint(ANCHO, ALTO));
		S->SetFullscreenMode(MODO);
		S->SetVSyncEnabled(true);
		S->SetFrameRateLimit(FPS);
		S->ApplySettings(false);
	}
	if (GEngine)
	{
		GEngine->bEnableOnScreenDebugMessages = false;   // sin Print String en pantalla
	}
}
