// Al arrancar el build del LED fuerza: calidad Cinematic, resolucion interna 100 %, 2048x1280 pantalla completa,
// VSync, 60 fps y sin mensajes de depuracion en pantalla. En el editor no hace nada.
// En Unity seria un singleton (DontDestroyOnLoad) que aplica QualitySettings/Screen en Awake.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "IkeaConfigSubsystem.generated.h"

UCLASS()
class IKEA_NAVIDAD_API UIkeaConfigSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

private:
	void AplicarAlCargarMapa(UWorld* World);
	FDelegateHandle Handle;
	bool bAplicado = false;
};
