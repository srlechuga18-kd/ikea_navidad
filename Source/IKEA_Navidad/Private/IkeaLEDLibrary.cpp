#include "IkeaLEDLibrary.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "Engine/Engine.h"
#include "Components/SceneComponent.h"
#include "Components/LightComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/UnrealType.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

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
		if (Pista.Revelado.Num() > 0)
		{
			AplicarRevelado(WorldContextObject, Etiqueta, Pista, Tiempo, FPS);
		}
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

void UIkeaLEDLibrary::AplicarRevelado(const UObject* WorldContextObject, FName Etiqueta, const FPistaAnimacion& Pista, float Tiempo, float FPS)
{
	USceneComponent* C = BuscarComponenteDeco(WorldContextObject, Etiqueta, Pista.Componente);
	const int32 Num = Pista.Revelado.Num();
	if (!C || Num == 0)
	{
		return;
	}
	const float Frame = FMath::Clamp(Tiempo * FPS, 0.f, float(Num - 1));
	const int32 I0 = FMath::FloorToInt(Frame);
	const int32 I1 = FMath::Min(I0 + 1, Num - 1);
	const FVector2D& A = Pista.Revelado[I0];
	const FVector2D& B = Pista.Revelado[I1];
	FVector2D R;
	if (A.X > A.Y || B.X > B.Y)
	{
		R = (Frame - I0) < 0.5f ? A : B;      // uno de los dos es "nada visible": sin interpolar
	}
	else
	{
		R = A + (B - A) * (double)(Frame - I0);
	}
	// Como un MaterialPropertyBlock de Unity: cada pieza de la guirnalda usa su propia instancia dinamica
	// (los demas objetos con el mismo material no se ven afectados).
	TArray<USceneComponent*> Piezas;
	C->GetChildrenComponents(true, Piezas);   // (vacia el arreglo antes de llenarlo: C se agrega despues)
	Piezas.Add(C);
	for (USceneComponent* S : Piezas)
	{
		UPrimitiveComponent* P = Cast<UPrimitiveComponent>(S);
		if (!P)
		{
			continue;
		}
		for (int32 i = 0; i < P->GetNumMaterials(); ++i)
		{
			UMaterialInstanceDynamic* MID = Cast<UMaterialInstanceDynamic>(P->GetMaterial(i));
			if (!MID)
			{
				MID = P->CreateAndSetMaterialInstanceDynamic(i);
			}
			if (MID)
			{
				MID->SetScalarParameterValue(TEXT("RevMin"), (float)R.X);
				MID->SetScalarParameterValue(TEXT("RevMax"), (float)R.Y);
				MID->SetVectorParameterValue(TEXT("RevDir"), FLinearColor((float)Pista.RevDir.X, (float)Pista.RevDir.Y, (float)Pista.RevDir.Z, 0.f));
			}
		}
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


// ---------- Decoracion por respuesta ----------
// Los controladores son Blueprints (BP_ObjetoDecorativo): sus variables y eventos se leen por NOMBRE con
// reflexion. En Unity seria GetComponent + SendMessage("Aparecer"). Si renombras una variable o un
// evento en el Blueprint, hay que cambiar el nombre aqui.
namespace
{
	UObject* LeerObjeto(UObject* O, FName Nombre)
	{
		if (FObjectPropertyBase* P = FindFProperty<FObjectPropertyBase>(O->GetClass(), Nombre))
		{
			return P->GetObjectPropertyValue_InContainer(O);
		}
		return nullptr;
	}

	FName LeerNombre(UObject* O, FName Nombre)
	{
		if (FNameProperty* P = FindFProperty<FNameProperty>(O->GetClass(), Nombre))
		{
			return P->GetPropertyValue_InContainer(O);
		}
		return NAME_None;
	}

	float LeerFloat(UObject* O, FName Nombre)
	{
		// En UE5 las variables "Float" de Blueprint son double
		if (FDoubleProperty* D = FindFProperty<FDoubleProperty>(O->GetClass(), Nombre))
		{
			return float(D->GetPropertyValue_InContainer(O));
		}
		if (FFloatProperty* F = FindFProperty<FFloatProperty>(O->GetClass(), Nombre))
		{
			return F->GetPropertyValue_InContainer(O);
		}
		return 0.f;
	}

	bool LlamarEvento(UObject* O, FName Evento)
	{
		UFunction* F = O->FindFunction(Evento);
		if (!F || F->ParmsSize > 0)
		{
			UE_LOG(LogTemp, Warning, TEXT("[IKEA] %s no tiene el evento '%s' (sin parametros)"), *O->GetName(), *Evento.ToString());
			return false;
		}
		O->ProcessEvent(F, nullptr);
		return true;
	}
}

float UIkeaLEDLibrary::AplicarRespuestaDeco(const UObject* WorldContextObject, UOpcionDecoracion* Nueva, bool bAnimar)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (!World || !Nueva)
	{
		return 0.f;
	}
	float Fin = 0.f;
	int32 Aparecen = 0, Esconden = 0;
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		UOpcionDecoracion* Op = Cast<UOpcionDecoracion>(LeerObjeto(*It, TEXT("Opcion")));
		if (!Op || Op->Pregunta != Nueva->Pregunta)
		{
			continue;   // no es controlador de decoracion, o es de otra pregunta
		}
		USceneComponent* Raiz = BuscarComponenteDeco(WorldContextObject, LeerNombre(*It, TEXT("EtiquetaDeco")), LeerNombre(*It, TEXT("Raiz")));
		const bool bVisible = Raiz && Raiz->IsVisible();
		if (Op == Nueva)
		{
			if (bVisible)
			{
				continue;   // ya estaba: no repetir la animacion
			}
			if (bAnimar && LlamarEvento(*It, TEXT("Aparecer")))
			{
				Fin = FMath::Max(Fin, LeerFloat(*It, TEXT("Retraso")) + LeerFloat(*It, TEXT("Duracion")));
			}
			else if (!bAnimar)
			{
				LlamarEvento(*It, TEXT("MostrarFinal"));
			}
			++Aparecen;
		}
		else if (bVisible)
		{
			LlamarEvento(*It, TEXT("AlResetear"));   // otra opcion de la misma pregunta (cambio de respuesta)
			++Esconden;
		}
	}
	UE_LOG(LogTemp, Log, TEXT("[IKEA] Respuesta P%d O%d: %d aparecen (%s), %d se esconden, termina en %.2f s"),
		Nueva->Pregunta, Nueva->Opcion, Aparecen, bAnimar ? TEXT("animado") : TEXT("sin animar"), Esconden, Fin);
	return Fin;
}

int32 UIkeaLEDLibrary::PreguntasCerradas(const FString& Pantalla, const FString& Json)
{
	if (Pantalla == TEXT("quiz"))
	{
		// Como JsonUtility en Unity: leemos state.questionIndex (la pregunta que esta EN PANTALLA, base cero)
		TSharedPtr<FJsonObject> Raiz;
		const TSharedPtr<FJsonObject>* Estado = nullptr;
		double Indice = 0.0;
		if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Raiz) && Raiz.IsValid()
			&& Raiz->TryGetObjectField(TEXT("state"), Estado) && Estado && Estado->IsValid()
			&& (*Estado)->TryGetNumberField(TEXT("questionIndex"), Indice))
		{
			return FMath::Clamp(static_cast<int32>(Indice), 0, 3);
		}
		return 0;
	}
	static const TSet<FString> DespuesDelQuiz = {
		TEXT("scene.building"), TEXT("scene.ready"), TEXT("photo.prepare"), TEXT("photo.countdown"),
		TEXT("photo.capture"), TEXT("photo.preview"), TEXT("delivery"), TEXT("complete") };
	return DespuesDelQuiz.Contains(Pantalla) ? 3 : 0;
}

float UIkeaLEDLibrary::AplicarRespuestasCerradas(const UObject* WorldContextObject, const TArray<UOpcionDecoracion*>& Respuestas, int32 Cerradas, bool bAnimar)
{
	float Fin = 0.f;
	for (UOpcionDecoracion* R : Respuestas)
	{
		if (R && R->Pregunta <= Cerradas)
		{
			Fin = FMath::Max(Fin, AplicarRespuestaDeco(WorldContextObject, R, bAnimar));
		}
	}
	return Fin;
}

float UIkeaLEDLibrary::AsegurarRespuestasDeco(const UObject* WorldContextObject, const TArray<UOpcionDecoracion*>& Respuestas, bool bAnimar)
{
	float Fin = 0.f;
	for (UOpcionDecoracion* R : Respuestas)
	{
		Fin = FMath::Max(Fin, AplicarRespuestaDeco(WorldContextObject, R, bAnimar));
	}
	return Fin;
}

void UIkeaLEDLibrary::ReemplazarRespuesta(TArray<UOpcionDecoracion*>& Respuestas, UOpcionDecoracion* Nueva)
{
	if (!Nueva)
	{
		return;
	}
	Respuestas.RemoveAll([Nueva](const UOpcionDecoracion* R) { return !R || R->Pregunta == Nueva->Pregunta; });
	Respuestas.Add(Nueva);
}
