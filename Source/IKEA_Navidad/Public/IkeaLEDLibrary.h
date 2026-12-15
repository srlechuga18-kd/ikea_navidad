// Funciones utilitarias del LED, disponibles en cualquier Blueprint como nodos sueltos.
// En Unity seria una "static class" con metodos static.

#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "DecoracionTypes.h"
#include "OpcionDecoracion.h"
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

	// ---------- Decoracion importada de Blender (leccion 9b) ----------

	/** Busca un componente por nombre dentro de los actores que tengan la etiqueta indicada. */
	UFUNCTION(BlueprintCallable, Category = "IKEA|Decoracion", meta = (WorldContext = "WorldContextObject"))
	static USceneComponent* BuscarComponenteDeco(const UObject* WorldContextObject, FName Etiqueta, FName Componente);

	/** Muestra u oculta un elemento de la decoracion (su componente raiz y todo lo que cuelga de el, luces incluidas). */
	UFUNCTION(BlueprintCallable, Category = "IKEA|Decoracion", meta = (WorldContext = "WorldContextObject"))
	static void MostrarElementoDeco(const UObject* WorldContextObject, FName Etiqueta, FName Raiz, bool bVisible);

	/** Pone cada componente en la pose de la animacion de arte en el segundo Tiempo (interpola entre frames). */
	UFUNCTION(BlueprintCallable, Category = "IKEA|Decoracion", meta = (WorldContext = "WorldContextObject"))
	static void AplicarPistas(const UObject* WorldContextObject, FName Etiqueta, const TArray<FPistaAnimacion>& Pistas, float Tiempo, float FPS = 24.f);

	/** Guirnaldas que se enrollan: mueve RevMin/RevMax de sus materiales segun la pista (lo llama AplicarPistas). */
	static void AplicarRevelado(const UObject* WorldContextObject, FName Etiqueta, const FPistaAnimacion& Pista, float Tiempo, float FPS);

	/** "Pop" para elementos sin animacion de arte: escala desde 0 (Escalar/Desvanecer) o cae 50 cm (Caer). */
	UFUNCTION(BlueprintCallable, Category = "IKEA|Decoracion", meta = (WorldContext = "WorldContextObject"))
	static void AplicarPop(const UObject* WorldContextObject, FName Etiqueta, FName Raiz, const FTransform& FinalRaiz, float Alpha, EAnimacionAparicion Tipo);

	/** Sube la intensidad de las luces que cuelgan del adorno (farol, muneco) de 0 a su valor original.
	 *  Factor 0 = apagadas, 1 = intensidad importada. Asi la luz llega junto con su adorno, no de golpe. */
	UFUNCTION(BlueprintCallable, Category = "IKEA|Decoracion", meta = (WorldContext = "WorldContextObject"))
	static void AjustarLucesDeco(const UObject* WorldContextObject, FName Etiqueta, FName Raiz, float Factor);

	// ---------- Decoracion por respuesta (cambio del 12 dic: cada respuesta anima su conjunto) ----------

	/**
	 * Pone en la sala el conjunto de UNA respuesta: recorre los BP_ObjetoDecorativo de esa pregunta;
	 * los de la opcion elegida aparecen (evento "Aparecer", o "MostrarFinal" si bAnimar = false) y los de
	 * las otras opciones de la MISMA pregunta se esconden ("AlResetear").
	 * Los que ya estan visibles no se tocan: contestar lo mismo dos veces no repite la animacion.
	 * Regresa cuantos segundos faltan para que termine la animacion que arranco (0 si no animo nada).
	 */
	UFUNCTION(BlueprintCallable, Category = "IKEA|Decoracion", meta = (WorldContext = "WorldContextObject"))
	static float AplicarRespuestaDeco(const UObject* WorldContextObject, UOpcionDecoracion* Nueva, bool bAnimar = true);

	/** AplicarRespuestaDeco para cada respuesta de la lista (red de seguridad al llegar a scene.building
	 *  o tras una reconexion). Regresa los segundos de la animacion mas larga que haya arrancado. */
	/**
	 * Cuantas preguntas del quiz ya quedaron CERRADAS (la familia ya le dio Continuar), segun la pantalla del touch:
	 * en "quiz" = state.questionIndex del mensaje (estar en la pregunta 2 = la 1 cerrada); despues del quiz = 3; antes = 0.
	 */
	UFUNCTION(BlueprintPure, Category = "IKEA|Quiz")
	static int32 PreguntasCerradas(const FString& Pantalla, const FString& Json);

	/**
	 * Anima (o muestra sin animar) las respuestas de las preguntas ya cerradas (Pregunta <= Cerradas).
	 * Las que ya se ven no se repiten. Regresa los segundos de la animacion mas larga que arranco.
	 */
	UFUNCTION(BlueprintCallable, Category = "IKEA|Decoracion", meta = (WorldContext = "WorldContextObject"))
	static float AplicarRespuestasCerradas(const UObject* WorldContextObject, const TArray<UOpcionDecoracion*>& Respuestas, int32 Cerradas, bool bAnimar = true);

	UFUNCTION(BlueprintCallable, Category = "IKEA|Decoracion", meta = (WorldContext = "WorldContextObject"))
	static float AsegurarRespuestasDeco(const UObject* WorldContextObject, const TArray<UOpcionDecoracion*>& Respuestas, bool bAnimar = true);

	/** Agrega la respuesta a la lista REEMPLAZANDO la que hubiera de la misma pregunta (si la familia regresa
	 *  y cambia de opinion no quedan dos respuestas para la pregunta 1). */
	UFUNCTION(BlueprintCallable, Category = "IKEA|Quiz")
	static void ReemplazarRespuesta(UPARAM(ref) TArray<UOpcionDecoracion*>& Respuestas, UOpcionDecoracion* Nueva);
};
