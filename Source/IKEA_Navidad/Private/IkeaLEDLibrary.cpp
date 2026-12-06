#include "IkeaLEDLibrary.h"

bool UIkeaLEDLibrary::EstadoDesdePantalla(const FString& Pantalla, EEstadoLED& Estado)
{
	// Tabla pantalla del touch -> estado del LED (ver Docs/BRIEF.md)
	if (Pantalla == TEXT("welcome") || Pantalla == TEXT("registration.name") || Pantalla == TEXT("registration.email")
		|| Pantalla == TEXT("delivery") || Pantalla == TEXT("complete"))
	{
		Estado = EEstadoLED::Bienvenida;
		return true;
	}
	if (Pantalla == TEXT("quiz"))
	{
		Estado = EEstadoLED::SalaGenerica;
		return true;
	}
	if (Pantalla == TEXT("scene.building"))
	{
		Estado = EEstadoLED::Decorando;
		return true;
	}
	if (Pantalla == TEXT("scene.ready") || Pantalla == TEXT("photo.prepare"))
	{
		Estado = EEstadoLED::PrepararFoto;
		return true;
	}
	if (Pantalla == TEXT("photo.countdown"))
	{
		Estado = EEstadoLED::CuentaRegresiva;
		return true;
	}
	if (Pantalla == TEXT("photo.capture") || Pantalla == TEXT("photo.preview"))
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
