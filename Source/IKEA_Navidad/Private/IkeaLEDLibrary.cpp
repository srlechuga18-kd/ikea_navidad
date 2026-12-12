#include "IkeaLEDLibrary.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "Engine/Engine.h"
#include "Components/SceneComponent.h"
#include "Components/LightComponent.h"

bool UIkeaLEDLibrary::EstadoDesdePantalla(const FString& Pantalla, EEstadoLED& Estado)
{
	// Tabla pantalla del touch -> estado del LED (ver Docs/BRIEF.md)
	if (Pantalla == TEXT("welcome") || Pantalla == TEXT("registration.name") || Pantalla == TEXT("registration.email"))
	{
		Estado = EEstadoLED::Bienvenida;
		return true;
	}
	// complete = la familia termino: despedida ("Que siempre haya espacio...") hasta que el touch vuelva a welcome
	if (Pantalla == TEXT("complete"))
	{
		Estado = EEstadoLED::Despedida;
		return true;
	}
	if (Pantalla == TEXT("quiz"))
	{
		Estado = EEstadoLED::SalaGenerica;
		return true;
	}
	// scene.ready = "Tu Navidad ya esta aqui" en el touch: la sala decorada se luce sin UI encima.
	// Mismo estado que el armado, asi la guarda de CambiarEstado no repite la animacion.
	if (Pantalla == TEXT("scene.building") || Pantalla == TEXT("scene.ready"))
	{
		Estado = EEstadoLED::Decorando;
		return true;
	}
	if (Pantalla == TEXT("photo.prepare"))
	{
		Estado = EEstadoLED::PrepararFoto;
		return true;
	}
	if (Pantalla == TEXT("photo.countdown"))
	{
		Estado = EEstadoLED::CuentaRegresiva;
		return true;
	}
	// delivery (imprimir/enviar): la familia sigue frente al set, la sala decorada se queda hasta "complete"
	if (Pantalla == TEXT("photo.capture") || Pantalla == TEXT("photo.preview") || Pantalla == TEXT("delivery"))
	{
		Estado = EEstadoLED::FotoTomada;
		return true;
	}
	// "error" o pantallas desconocidas: no tocamos el LED
	return false;
}

bool UIkeaLEDLibrary::EstadoMuestraDecoracion(EEstadoLED Estado)
{
	switch (Estado)
	{
	case EEstadoLED::Decorando:
	case EEstadoLED::PrepararFoto:
	case EEstadoLED::CuentaRegresiva:
	case EEstadoLED::FotoTomada:
		return true;
	default:
		return false;
	}
}

USceneComponent* UIkeaLEDLibrary::BuscarComponenteDeco(const UObject* WorldContextObject, FName Etiqueta, FName Componente)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (!World || Componente.IsNone())
	{
		return nullptr;
	}
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		if (!It->ActorHasTag(Etiqueta))
		{
			continue;
		}
		TInlineComponentArray<USceneComponent*> Componentes(*It);
		for (USceneComponent* C : Componentes)
		{
			if (C && C->GetFName() == Componente)
			{
				return C;
			}
		}
	}
	return nullptr;
}

void UIkeaLEDLibrary::MostrarElementoDeco(const UObject* WorldContextObject, FName Etiqueta, FName Raiz, bool bVisible)
{
	if (USceneComponent* C = BuscarComponenteDeco(WorldContextObject, Etiqueta, Raiz))
	{
		C->SetVisibility(bVisible, /*bPropagateToChildren*/ true);
		C->SetHiddenInGame(!bVisible, /*bPropagateToChildren*/ true);
	}
}

void UIkeaLEDLibrary::AplicarPistas(const UObject* WorldContextObject, FName Etiqueta, const TArray<FPistaAnimacion>& Pistas, float Tiempo, float FPS)
{
	for (const FPistaAnimacion& Pista : Pistas)
	{
		const int32 Num = Pista.Cuadros.Num();
		USceneComponent* C = Num > 0 ? BuscarComponenteDeco(WorldContextObject, Etiqueta, Pista.Componente) : nullptr;
		if (!C)
		{
			continue;
		}
		const float Frame = FMath::Clamp(Tiempo * FPS, 0.f, float(Num - 1));
		const int32 I0 = FMath::FloorToInt(Frame);
		const int32 I1 = FMath::Min(I0 + 1, Num - 1);
		FTransform Delta;
		Delta.Blend(Pista.Cuadros[I0], Pista.Cuadros[I1], Frame - I0);
		// Delta se aplica en el espacio local del objeto, antes de su pose final (Blender: Final @ Delta)
		C->SetRelativeTransform(Delta * Pista.Final);
	}
}

void UIkeaLEDLibrary::AplicarPop(const UObject* WorldContextObject, FName Etiqueta, FName Raiz, const FTransform& FinalRaiz, float Alpha, EAnimacionAparicion Tipo)
{
	USceneComponent* C = BuscarComponenteDeco(WorldContextObject, Etiqueta, Raiz);
	if (!C)
	{
		return;
	}
	if (Tipo == EAnimacionAparicion::Caer)
	{
		C->SetRelativeTransform(FinalRaiz);
		C->AddWorldOffset(FVector(0.f, 0.f, 50.f * (1.f - Alpha)));
		return;
	}
	FTransform T = FinalRaiz;
	T.SetScale3D(FinalRaiz.GetScale3D() * FMath::Max(Alpha, 0.f));
	C->SetRelativeTransform(T);
}


void UIkeaLEDLibrary::AjustarLucesDeco(const UObject* WorldContextObject, FName Etiqueta, FName Raiz, float Factor)
{
	USceneComponent* R = BuscarComponenteDeco(WorldContextObject, Etiqueta, Raiz);
	if (!R)
	{
		return;
	}
	// La luz no puede ir delante del adorno: arte lo tiene en escala 0 casi toda la animacion y aparece
	// al final (pop). Mientras la escala sea 0 la luz queda apagada y sube junto con el tamano del adorno.
	// (Ademas, con el padre en escala 0 la luz colgada se colapsa al pivote del adorno, dentro del mueble.)
	Factor = FMath::Min(Factor, (float)R->GetRelativeScale3D().GetMax());
	// Intensidad original de cada luz, guardada la primera vez que la tocamos
	static TMap<TWeakObjectPtr<ULightComponent>, float> Base;
	TArray<USceneComponent*> Hijos;
	R->GetChildrenComponents(/*bIncludeAllDescendants*/ true, Hijos);
	for (USceneComponent* C : Hijos)
	{
		if (ULightComponent* L = Cast<ULightComponent>(C))
		{
			float* B = Base.Find(L);
			if (!B)
			{
				B = &Base.Add(L, L->Intensity);
			}
			L->SetIntensity(*B * FMath::Clamp(Factor, 0.f, 1.f));
		}
	}
}
