// Envía la pregunta con fetch y pinta la respuesta según llega.
// Sin JavaScript, el formulario se envía de forma normal y todo sigue funcionando.
(function () {
    "use strict";

    const formulario = document.querySelector(".chat-form[data-stream]");
    if (!formulario || !window.fetch || !window.TextDecoder) {
        return;
    }
    const tarjeta = formulario.closest(".chat-card");
    const boton = formulario.querySelector("button[type=submit]");

    function lista() {
        let mensajes = tarjeta.querySelector(".chat-messages");
        if (!mensajes) {
            mensajes = document.createElement("ol");
            mensajes.className = "chat-messages";
            const vacio = tarjeta.querySelector(".chat-empty");
            if (vacio) {
                vacio.replaceWith(mensajes);
            } else {
                tarjeta.prepend(mensajes);
            }
        }
        return mensajes;
    }

    function burbuja(rol, texto) {
        const elemento = document.createElement("li");
        elemento.className = "chat-message chat-message--" + rol;
        const autor = document.createElement("p");
        autor.className = "chat-author";
        autor.textContent = rol === "user" ? "Tú" : "Asistente";
        const contenido = document.createElement("p");
        contenido.className = "chat-text";
        contenido.textContent = texto;
        elemento.append(autor, contenido);
        lista().append(elemento);
        return elemento;
    }

    function mostrarError(mensaje) {
        let aviso = tarjeta.querySelector(".chat-error[data-stream-error]");
        if (!aviso) {
            aviso = document.createElement("p");
            aviso.className = "chat-error";
            aviso.setAttribute("role", "alert");
            aviso.dataset.streamError = "";
            formulario.before(aviso);
        }
        aviso.textContent = mensaje;
    }

    formulario.addEventListener("submit", async function (evento) {
        const datos = new FormData(formulario);
        if (!String(datos.get("pregunta") || "").trim()) {
            return; // El servidor muestra el aviso de pregunta vacía.
        }
        evento.preventDefault();
        boton.disabled = true;

        const pregunta = burbuja("user", datos.get("pregunta"));
        const respuesta = burbuja("assistant", "");
        const texto = respuesta.querySelector(".chat-text");
        texto.setAttribute("aria-live", "polite");

        function fallar(mensaje) {
            pregunta.remove();
            respuesta.remove();
            mostrarError(mensaje);
            boton.disabled = false;
        }

        let servidor;
        try {
            servidor = await fetch(formulario.dataset.stream, { method: "POST", body: datos });
        } catch (fallo) {
            fallar("No se ha podido conectar con el servidor.");
            return;
        }
        if (!servidor.ok) {
            const datosError = await servidor.json().catch(() => ({}));
            fallar(datosError.mensaje || "No se ha podido enviar la pregunta.");
            return;
        }

        // Cada línea es un JSON: {"tipo": "texto" | "fin" | "error", ...}.
        const lector = servidor.body.getReader();
        const decodificador = new TextDecoder();
        let pendiente = "";
        for (;;) {
            const { value, done } = await lector.read();
            if (done) {
                break;
            }
            pendiente += decodificador.decode(value, { stream: true });
            const lineas = pendiente.split("\n");
            pendiente = lineas.pop();
            for (const linea of lineas) {
                if (!linea.trim()) {
                    continue;
                }
                const parte = JSON.parse(linea);
                if (parte.tipo === "texto") {
                    texto.textContent += parte.texto;
                } else if (parte.tipo === "error") {
                    fallar(parte.mensaje);
                    return;
                } else if (parte.tipo === "fin") {
                    // El turno ya está guardado: recargar muestra la conversación,
                    // el contador y el botón de nueva conversación actualizados.
                    window.location.assign(formulario.action);
                    return;
                }
            }
        }
        fallar("La respuesta se ha cortado antes de terminar. No se ha guardado.");
    });
})();
