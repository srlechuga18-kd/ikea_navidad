#include "OpcionDecoracion.h"

FSeleccionQuiz UOpcionDecoracion::GetSeleccion() const
{
	FSeleccionQuiz S;
	S.Pregunta = Pregunta;
	S.Opcion = Opcion;
	return S;
}

bool UOpcionDecoracion::CoincideCon(const FSeleccionQuiz& Seleccion) const
{
	return Seleccion.Pregunta == Pregunta && Seleccion.Opcion == Opcion;
}

UOpcionDecoracion* UOpcionDecoracion::Buscar(const TArray<UOpcionDecoracion*>& Lista, int32 InPregunta, int32 InOpcion)
{
	for (UOpcionDecoracion* Item : Lista)
	{
		if (Item && Item->Pregunta == InPregunta && Item->Opcion == InOpcion)
		{
			return Item;
		}
	}
	return nullptr;
}

UOpcionDecoracion* UOpcionDecoracion::BuscarPorId(const TArray<UOpcionDecoracion*>& Lista, const FString& InQuestionId, const FString& InOptionId)
{
	for (UOpcionDecoracion* Item : Lista)
	{
		if (Item && Item->QuestionId == InQuestionId && Item->OptionId == InOptionId)
		{
			return Item;
		}
	}
	return nullptr;
}

FSeleccionQuiz UOpcionDecoracion::SeleccionDesdeIndices(int32 QuestionIndex, int32 OptionIndex)
{
	FSeleccionQuiz S;
	S.Pregunta = QuestionIndex + 1; // el protocolo cuenta desde 0, nosotros desde 1
	S.Opcion = OptionIndex + 1;
	return S;
}
