// Data Asset: describe UNA de las 9 opciones del quiz.
// En Unity esto es un ScriptableObject: un asset con datos que vive en el proyecto,
// no en el nivel, y que muchos actores pueden referenciar.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "DecoracionTypes.h"
#include "OpcionDecoracion.generated.h"

UCLASS(BlueprintType)
class IKEA_NAVIDAD_API UOpcionDecoracion : public UDataAsset
{
	GENERATED_BODY()

public:
	/** A que pregunta pertenece (1-3). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Quiz", meta = (ClampMin = "1", ClampMax = "3"))
	int32 Pregunta = 1;

	/** Que opcion es dentro de esa pregunta (1-3). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Quiz", meta = (ClampMin = "1", ClampMax = "3"))
	int32 Opcion = 1;

	/** Nombre legible (para depurar y para la UI si hiciera falta). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Quiz")
	FText Nombre;

	/** Color para distinguir la opcion mientras usamos placeholders. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Debug")
	FLinearColor ColorDebug = FLinearColor::White;

	/** La seleccion que representa este asset. */
	UFUNCTION(BlueprintPure, Category = "Quiz")
	FSeleccionQuiz GetSeleccion() const;

	/** True si este asset es la opcion elegida en esa seleccion. */
	UFUNCTION(BlueprintPure, Category = "Quiz")
	bool CoincideCon(const FSeleccionQuiz& Seleccion) const;

	/** Busca en una lista la opcion de (Pregunta, Opcion). Regresa None si no esta. */
	UFUNCTION(BlueprintPure, Category = "Quiz")
	static UOpcionDecoracion* Buscar(const TArray<UOpcionDecoracion*>& Lista, int32 InPregunta, int32 InOpcion);
};
