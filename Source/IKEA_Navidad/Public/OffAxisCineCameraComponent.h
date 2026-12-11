// Camara para pantallas LED: hace que el LED funcione como una "ventana" vista desde la camara real.
//
// Convencion del nivel (todo en cm, igual que el mundo real):
//   - El plano del LED esta en X = PlanoLED_X (por defecto 0). La sala virtual vive DETRAS (X > 0).
//   - El piso real esta en Z = 0.
//   - Esta camara se coloca donde esta la camara real (montaje B, 11 dic: X = -530, Y = 0, Z = 125) con rotacion 0 (mirando hacia +X).
// Con eso calcula sola el angulo de vision y el lens shift para que el encuadre coincida EXACTO con el LED.

#pragma once

#include "CoreMinimal.h"
#include "CineCameraComponent.h"
#include "OffAxisCineCameraComponent.generated.h"

UCLASS(ClassGroup = Camera, meta = (BlueprintSpawnableComponent))
class IKEA_NAVIDAD_API UOffAxisCineCameraComponent : public UCineCameraComponent
{
	GENERATED_BODY()
public:
	/** Si esta apagado, se comporta como una CineCamera normal (usa su lente). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LED")
	bool bUsarProyeccionLED = true;

	/** Posicion X del plano del LED en el mundo. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LED", meta = (Units = "cm"))
	float PlanoLED_X = 0.f;

	/** Centro horizontal (Y) del LED en el mundo. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LED", meta = (Units = "cm"))
	float CentroLED_Y = 0.f;

	/** Altura (Z) del borde inferior del LED. 0 = empieza en el piso. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LED", meta = (Units = "cm"))
	float BaseLED_Z = 0.f;

	/** Ancho fisico del LED. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LED", meta = (Units = "cm", ClampMin = "1"))
	float AnchoLED = 400.f;

	/** Alto fisico del LED. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LED", meta = (Units = "cm", ClampMin = "1"))
	float AltoLED = 250.f;

	/** Por si la imagen se desplaza al reves: invierte el sentido del lens shift vertical. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LED|Avanzado")
	bool bInvertirShiftVertical = false;

	/** Lens shift calculado (en fracciones de medio encuadre). Util para depurar desde Blueprints. */
	UFUNCTION(BlueprintPure, Category = "LED")
	FVector2D GetLensShift() const;

	/** Angulo de vision horizontal calculado, en grados. */
	UFUNCTION(BlueprintPure, Category = "LED")
	float GetFOVHorizontal() const;

	// Unreal llama esto cada frame para preguntarle a la camara "que ves?".
	virtual void GetCameraView(float DeltaTime, FMinimalViewInfo& DesiredView) override;
};
