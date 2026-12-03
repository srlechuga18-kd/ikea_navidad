#include "OffAxisCineCameraComponent.h"

FVector2D UOffAxisCineCameraComponent::GetLensShift() const
{
	const FVector Cam = GetComponentLocation();

	// Cuanto esta el centro del LED desplazado respecto a la camara,
	// expresado en "medios encuadres" (1.0 = medio LED).
	const float ShiftX = (CentroLED_Y - Cam.Y) / (AnchoLED * 0.5f);
	const float CentroLED_Z = BaseLED_Z + AltoLED * 0.5f;
	float ShiftY = (CentroLED_Z - Cam.Z) / (AltoLED * 0.5f);
	if (bInvertirShiftVertical)
	{
		ShiftY = -ShiftY;
	}
	return FVector2D(ShiftX, ShiftY);
}

float UOffAxisCineCameraComponent::GetFOVHorizontal() const
{
	const float Distancia = PlanoLED_X - GetComponentLocation().X;
	if (Distancia <= KINDA_SMALL_NUMBER)
	{
		return FieldOfView; // camara detras del LED: no tiene sentido, usamos la normal
	}
	// Triangulo: medio ancho del LED / distancia = tangente de medio angulo
	return FMath::RadiansToDegrees(2.f * FMath::Atan((AnchoLED * 0.5f) / Distancia));
}

void UOffAxisCineCameraComponent::GetCameraView(float DeltaTime, FMinimalViewInfo& DesiredView)
{
	// Primero dejamos que la CineCamera haga todo lo normal (posicion, post-proceso, etc.)
	Super::GetCameraView(DeltaTime, DesiredView);

	if (!bUsarProyeccionLED || PlanoLED_X - GetComponentLocation().X <= KINDA_SMALL_NUMBER)
	{
		return;
	}

	// Luego reemplazamos el "lente": el encuadre es exactamente el rectangulo del LED.
	DesiredView.FOV = GetFOVHorizontal();
	DesiredView.AspectRatio = AnchoLED / AltoLED;
	DesiredView.bConstrainAspectRatio = true;
	DesiredView.OffCenterProjectionOffset = GetLensShift();
}
