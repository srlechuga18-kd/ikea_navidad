// Funciones utilitarias del LED, disponibles en cualquier Blueprint como nodos sueltos.
// En Unity seria una "static class" con metodos static.

#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "DecoracionTypes.h"
#include "IkeaLEDLibrary.generated.h"

UCLASS()
class IKEA_NAVIDAD_API UIkeaLEDLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/**
	 * Traduce la pantalla del touch (ej. "photo.countdown") al estado del LED.
	 * Regresa false si la pantalla no cambia el LED (ej. "error" o una desconocida):
	 * en ese caso el LED se queda como esta.
	 */
	UFUNCTION(BlueprintPure, Category = "IKEA|LED")
	static bool EstadoDesdePantalla(const FString& Pantalla, EEstadoLED& Estado);

	/** True en los estados donde la sala debe verse decorada. */
	UFUNCTION(BlueprintPure, Category = "IKEA|LED")
	static bool EstadoMuestraDecoracion(EEstadoLED Estado);
};
