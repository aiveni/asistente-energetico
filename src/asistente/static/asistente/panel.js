// Componente Alpine del panel lateral del chat (partials/_chat_panel.html).
// Pide el contenido al servidor la primera vez que se abre y activa chat.js dentro.
document.addEventListener("alpine:init", function () {
    "use strict";

    window.Alpine.data("panelChat", function (url) {
        return {
            abierto: false,
            cargado: false,

            abrir() {
                this.abierto = true;
                if (this.cargado) {
                    this.enfocar();
                } else {
                    this.cargar();
                }
            },

            cerrar() {
                this.abierto = false;
            },

            // Trae la conversación (o el aviso para entrar) y la mete en el panel.
            async cargar() {
                const direccion = url + "?desde=" + encodeURIComponent(window.location.pathname);
                try {
                    const respuesta = await fetch(direccion, { credentials: "same-origin" });
                    if (!respuesta.ok) {
                        throw new Error(String(respuesta.status));
                    }
                    this.$refs.cuerpo.innerHTML = await respuesta.text();
                } catch (fallo) {
                    this.$refs.cuerpo.innerHTML = "";
                    const aviso = document.createElement("p");
                    aviso.className = "chat-error";
                    aviso.textContent = "No se ha podido abrir el asistente. Inténtalo de nuevo.";
                    this.$refs.cuerpo.append(aviso);
                    return;
                }
                this.cargado = true;
                const tarjeta = this.$refs.cuerpo.querySelector(".chat-card");
                if (tarjeta) {
                    window.activarChat(tarjeta, () => this.cargar());
                    this.activarReinicio(tarjeta);
                }
                this.enfocar();
            },

            // «Nueva conversación» se envía sin salir de la página.
            activarReinicio(tarjeta) {
                const reinicio = tarjeta.querySelector(".chat-reset");
                if (!reinicio) {
                    return;
                }
                reinicio.addEventListener("submit", async (evento) => {
                    evento.preventDefault();
                    const datos = new FormData(reinicio);
                    datos.set("reiniciar", "1");
                    await fetch(reinicio.action, { method: "POST", body: datos, credentials: "same-origin" });
                    this.cargar();
                });
            },

            // Lleva el foco a la caja de texto y baja al último mensaje.
            enfocar() {
                this.$nextTick(() => {
                    const caja = this.$refs.cuerpo.querySelector("textarea");
                    const mensajes = this.$refs.cuerpo.querySelector(".chat-messages");
                    if (mensajes) {
                        mensajes.lastElementChild?.scrollIntoView({ block: "end" });
                    }
                    if (caja) {
                        caja.focus();
                    }
                });
            },
        };
    });
});
