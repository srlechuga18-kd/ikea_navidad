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
