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
