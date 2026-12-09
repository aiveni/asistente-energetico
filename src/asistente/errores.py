"""Mensajes comprensibles para los errores de la API de OpenAI.

Lo comparten la demostración por consola y la vista web del chat.
"""

MENSAJE_CONEXION = (
    "No se ha podido completar la conexión con OpenAI. Revisa la conexión "
    "y vuelve a intentarlo; la petición no se ha reintentado."
)


def explicar_error_http(error):
    """Explica el estado sin volcar el cuerpo de la respuesta ni credenciales."""
    mensajes = {
        400: "OpenAI ha rechazado los parámetros. Revisa su compatibilidad con el modelo.",
        401: "OpenAI ha rechazado la clave. Comprueba OPENAI_API_KEY en tu .env local.",
        403: "Tu proyecto no tiene permiso para esta consulta. Revisa los permisos de la clave y del modelo.",
        404: "No se encuentra el recurso solicitado. Comprueba OPENAI_MODEL y su disponibilidad en tu cuenta.",
        429: "Se ha alcanzado un límite de uso. Revisa la cuota y los límites de tu proyecto en OpenAI.",
    }
    mensaje = mensajes.get(error.status_code, "OpenAI ha devuelto un error del servicio. Inténtalo más tarde.")
    if error.status_code == 429 and error.code == "insufficient_quota":
        mensaje = "La cuota o el saldo de la API son insuficientes. Revisa la facturación de tu proyecto en OpenAI."

    # Solo se muestran nombres de parámetros conocidos, nunca texto arbitrario
    # recibido en el error: podría incluir datos de la petición del usuario.
    parametros_conocidos = {
        "model", "reasoning", "reasoning.effort", "include", "tools",
        "tools[0].parameters", "max_output_tokens", "tool_choice", "parallel_tool_calls",
    }
    if error.param in parametros_conocidos:
        mensaje += f" Parámetro: {error.param}."
    return f"HTTP {error.status_code}: {mensaje} La petición no se ha reintentado."
