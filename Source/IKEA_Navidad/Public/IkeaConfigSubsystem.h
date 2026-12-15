// Configuracion del build del LED leida de "ikea_led.json" (junto al ejecutable): resolucion, modo de pantalla,
// calidad, vsync, fps y mensajes de depuracion. Se edita con cualquier editor de texto, sin recompilar.
// En Unity seria un singleton (DontDestroyOnLoad) que lee un JSON en Awake. La IP/token del touch los lee
// el plugin IkeaPhotoBridge del mismo archivo.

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

	/** Ruta del ikea_led.json que se uso ("" si no se encontro: se quedan los valores por default). */
	UPROPERTY(BlueprintReadOnly, Category = "IKEA|Config")
	FString ArchivoConfig;

	/** Busca ikea_led.json junto al ejecutable / en la carpeta del proyecto. */
	static FString BuscarArchivoConfig();

private:
	void AplicarAlCargarMapa(UWorld* World);
	FDelegateHandle Handle;
	bool bAplicado = false;
};
