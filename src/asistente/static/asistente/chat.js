// Envía la pregunta con fetch y pinta la respuesta según llega.
// Sirve en la página /asistente/ y en el panel lateral (panel.js).
// Sin JavaScript, el formulario se envía de forma normal y todo sigue funcionando.
(function () {
    "use strict";

    if (!window.fetch || !window.TextDecoder) {
        return;
    }

    // Activa el chat dentro de «raiz» (un .chat-card). Al terminar una respuesta
    // llama a alTerminar(): la página se recarga; el panel vuelve a pedir su contenido.
    function activarChat(raiz, alTerminar) {
        const formulario = raiz.querySelector(".chat-form[data-stream]");
        if (!formulario) {
            return; // Sin sesión no hay formulario: solo el enlace para entrar.
        }
        const boton = formulario.querySelector("button[type=submit]");

        function lista() {
            let mensajes = raiz.querySelector(".chat-messages");
            if (!mensajes) {
                mensajes = document.createElement("ol");
                mensajes.className = "chat-messages";
                const vacio = raiz.querySelector(".chat-empty");
                if (vacio) {
                    vacio.replaceWith(mensajes);
                } else {
                    formulario.before(mensajes);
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
            elemento.scrollIntoView({ block: "end" });
            return elemento;
        }

        function mostrarError(mensaje) {
            let aviso = raiz.querySelector(".chat-error[data-stream-error]");
            if (!aviso) {
                aviso = document.createElement("p");
                aviso.className = "chat-error";
                aviso.setAttribute("role", "alert");
                aviso.dataset.streamError = "";
                formulario.before(aviso);
            }
            aviso.textContent = mensaje;
        }

        // Las preguntas de ejemplo se envían con un clic.
        raiz.querySelectorAll(".chat-suggestion").forEach(function (sugerencia) {
            sugerencia.addEventListener("click", function () {
                formulario.querySelector("textarea").value = sugerencia.textContent.trim();
                formulario.requestSubmit();
            });
        });

        // Enter envía; Mayúsculas + Enter hace un salto de línea.
        formulario.addEventListener("keydown", function (evento) {
            if (evento.key === "Enter" && !evento.shiftKey && evento.target.tagName === "TEXTAREA") {
                evento.preventDefault();
                formulario.requestSubmit();
            }
        });

        formulario.addEventListener("submit", async function (evento) {
            const datos = new FormData(formulario);
            if (!String(datos.get("pregunta") || "").trim()) {
                return; // El servidor muestra el aviso de pregunta vacía.
            }
            evento.preventDefault();
            if (boton.disabled) {
                return; // Ya hay una pregunta en camino.
            }
            boton.disabled = true;

            const pregunta = burbuja("user", datos.get("pregunta"));
            const respuesta = burbuja("assistant", "…");
            const texto = respuesta.querySelector(".chat-text");
            texto.setAttribute("aria-live", "polite");
            let primerTrozo = true;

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
                        if (primerTrozo) {
                            texto.textContent = ""; // Quita los puntos de «pensando».
                            primerTrozo = false;
                        }
                        texto.textContent += parte.texto;
                    } else if (parte.tipo === "error") {
                        fallar(parte.mensaje);
                        return;
                    } else if (parte.tipo === "fin") {
                        // El turno ya está guardado: se vuelve a pintar la conversación
                        // con el contador y el botón de nueva conversación al día.
                        alTerminar();
                        return;
                    }
                }
            }
            fallar("La respuesta se ha cortado antes de terminar. No se ha guardado.");
        });
    }

    window.activarChat = activarChat;

    // En la página /asistente/ el chat se activa solo; en el panel lo activa panel.js.
    document.addEventListener("DOMContentLoaded", function () {
        const pagina = document.querySelector(".chat-card[data-chat-page]");
        const formulario = pagina && pagina.querySelector(".chat-form");
        if (formulario) {
            activarChat(pagina, () => window.location.assign(formulario.action));
        }
    });
})();
