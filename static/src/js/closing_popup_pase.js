/**
 * Ventana de cierre de caja: renglón «Enviado a administración» (10/12/2026, pedido de Anael y Lucas).
 *
 * - Sugerencia = contado − fondo de referencia (nunca menos de 0). Mientras el vendedor no toque el
 *   renglón, la sugerencia sigue al contado.
 * - El vendedor puede cambiarlo para redondear; lo que no manda queda en la caja.
 * - No deja cerrar si el importe no es válido, es negativo o supera lo contado.
 * - Al confirmar, declara el importe al servidor (pos.session.yg_declarar_pase) y recién ahí cierra.
 *
 * La garantía está en el servidor: sin declaración, el pase se calcula como antes, y nunca saca más
 * de lo contado. Esto es la pantalla.
 *
 * Nombres de la ventana nativa (getInitialState, canConfirm, confirm, state.payments,
 * default_cash_details) leídos en el código de Odoo 20 el 10/12/2026: si cambian, reapuntar.
 */
import { ClosePosPopup } from "@point_of_sale/app/components/popups/closing_popup/closing_popup";
import { patch } from "@web/core/utils/patch";

patch(ClosePosPopup.prototype, {
    getInitialState() {
        const state = super.getInitialState(...arguments);
        state.ygEnviado = "";
        state.ygTocado = false;
        return state;
    },

    get ygActivo() {
        return Boolean(this.pos.config.cash_control && this.props.default_cash_details?.yg_pase_activo);
    },

    get ygFondo() {
        return this.props.default_cash_details?.yg_fondo_referencia || 0;
    },

    get ygContado() {
        const id = this.props.default_cash_details?.id;
        const counted = this.state.payments[id]?.counted;
        return this.parseValidCounted(counted || "0");
    },

    get ygSugerido() {
        return Math.max(0, this.ygContado - this.ygFondo);
    },

    /** Importe que se va a mandar, o NaN si lo tipeado no es un número válido. */
    get ygEnviado() {
        if (!this.state.ygTocado) {
            return this.ygSugerido;
        }
        const texto = this.state.ygEnviado;
        return this.pos.isValidFloat(texto) ? this.pos.parseCurrency(texto) : NaN;
    },

    get ygEnviadoTexto() {
        if (this.state.ygTocado) {
            return this.state.ygEnviado;
        }
        return this.pos.formatCurrency(this.ygSugerido, this.pos.config.currency_id.id, {
            noSymbol: true,
        });
    },

    get ygQueda() {
        return this.ygContado - (isNaN(this.ygEnviado) ? 0 : this.ygEnviado);
    },

    /** Texto del problema que impide cerrar, o "" si el importe está bien. */
    get ygError() {
        if (!this.ygActivo) {
            return "";
        }
        const enviado = this.ygEnviado;
        if (isNaN(enviado)) {
            return "El importe enviado no es un número válido.";
        }
        if (enviado < 0) {
            return "El importe enviado no puede ser negativo.";
        }
        if (enviado > this.ygContado + 0.001) {
            return "No se puede enviar más de lo contado.";
        }
        return "";
    },

    ygOnInput(ev) {
        this.state.ygEnviado = ev.target.value;
        this.state.ygTocado = true;
    },

    ygUsarSugerido() {
        this.state.ygEnviado = "";
        this.state.ygTocado = false;
    },

    canConfirm() {
        return super.canConfirm(...arguments) && !this.ygError;
    },

    async confirm() {
        if (this.ygActivo) {
            if (this.ygError) {
                return;
            }
            await this.pos.data.call("pos.session", "yg_declarar_pase", [
                this.pos.session.id,
                this.ygEnviado,
            ]);
        }
        return await super.confirm(...arguments);
    },
});
