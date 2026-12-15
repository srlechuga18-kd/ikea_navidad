// Tipos compartidos de la decoracion del quiz.
// En Unity esto serian un enum y un [System.Serializable] struct en un archivo comun.

#pragma once

#include "CoreMinimal.h"
#include "DecoracionTypes.generated.h"

/** Como aparece un objeto cuando se decora la sala (lo usaremos en la leccion 9). */
UENUM(BlueprintType)
enum class EAnimacionAparicion : uint8
{
	Escalar     UMETA(DisplayName = "Escalar (crece desde 0)"),
	Caer        UMETA(DisplayName = "Caer desde arriba"),
	Desvanecer  UMETA(DisplayName = "Aparecer con fade")
};

/**
 * Los estados de la pantalla LED. Varias pantallas del touch caen en el mismo estado
 * (ej. welcome, registration.name y registration.email son todas "Bienvenida").
 */
UENUM(BlueprintType)
enum class EEstadoLED : uint8
{
	Bienvenida       UMETA(DisplayName = "Bienvenida"),        // UI de bienvenida, sala sin decorar
	SalaGenerica     UMETA(DisplayName = "Sala generica"),     // durante el quiz, sin UI
	Decorando        UMETA(DisplayName = "Decorando"),         // animacion de decorado -> scene.ready
	PrepararFoto     UMETA(DisplayName = "Preparar foto"),     // sala decorada + UI "Hora de la foto"
	CuentaRegresiva  UMETA(DisplayName = "Cuenta regresiva"),  // numeros 10...0
	FotoTomada       UMETA(DisplayName = "Foto tomada"),       // sala decorada, sin UI (captura y preview)
	Despedida        UMETA(DisplayName = "Despedida")          // UI "Que siempre haya espacio..." antes del reinicio
};

/** Una respuesta del quiz: que opcion (1-3) se eligio en que pregunta (1-3). */
USTRUCT(BlueprintType)
struct FSeleccionQuiz
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Quiz", meta = (ClampMin = "1", ClampMax = "3"))
	int32 Pregunta = 1;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Quiz", meta = (ClampMin = "1", ClampMax = "3"))
	int32 Opcion = 1;
};

/**
 * Animacion de arte (muestreada en Blender) de UN componente de la decoracion importada.
 * Final = su transform relativo en reposo (como quedo al importar).
 * Cuadros = por cada frame, el "delta" local que se aplica antes de Final (Delta * Final).
 * En Unity seria un AnimationClip "horneado" a mano: una lista de poses por frame.
 */
USTRUCT(BlueprintType)
struct FPistaAnimacion
{
	GENERATED_BODY()

	/** Nombre del componente dentro del actor de decoracion importado. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Decoracion")
	FName Componente;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Decoracion")
	FTransform Final;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Decoracion")
	TArray<FTransform> Cuadros;

	/**
	 * Guirnaldas que "se enrollan" (15 dic): en vez de moverse, se REVELAN por altura.
	 * Por cuadro: X = RevMin, Y = RevMax (cm, altura relativa al origen del objeto). Si X > Y no se ve nada.
	 * Se aplica a los parametros RevMin/RevMax/RevDir de sus materiales (agregar_revelado.py).
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Decoracion")
	TArray<FVector2D> Revelado;

	/** "Arriba" del mundo en el espacio local del objeto (lo calcula el exportador). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Decoracion")
	FVector RevDir = FVector(0.f, 0.f, 1.f);
};
