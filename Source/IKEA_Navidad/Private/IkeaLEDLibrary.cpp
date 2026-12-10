#include "IkeaLEDLibrary.h"

bool UIkeaLEDLibrary::EstadoDesdePantalla(const FString& Pantalla, EEstadoLED& Estado)
{
	// Tabla pantalla del touch -> estado del LED (ver Docs/BRIEF.md)
	if (Pantalla == TEXT("welcome") || Pantalla == TEXT("registration.name") || Pantalla == TEXT("registration.email")
		|| Pantalla == TEXT("complete"))
	{
		Estado = EEstadoLED::Bienvenida;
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
