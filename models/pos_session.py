import logging

from odoo import _, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

_logger = logging.getLogger(__name__)


class PosSession(models.Model):
    _inherit = 'pos.session'

    yg_pase_efectivo_ids = fields.One2many('yaguven.pase.efectivo', 'session_id', string='Pase de efectivo')

    # Lo que el vendedor declara que manda a Tesorería, cargado en la ventana de cierre (10/12/2026,
    # pedido de Anael y Lucas). `yg_pase_declarado_ok` distingue «declaró 0» de «no declaró nada»
    # (pestaña del punto de venta abierta con la versión anterior): sin declaración, el pase sigue
    # calculándose como antes (contado − fondo de referencia).
    yg_pase_declarado = fields.Monetary(string='Enviado declarado por el vendedor', readonly=True)
    yg_pase_declarado_ok = fields.Boolean(string='El vendedor declaró el envío', readonly=True)

    def get_closing_control_data(self):
        """Suma a los datos de la ventana de cierre el fondo de referencia de la caja.

        Va dentro de `default_cash_details` (objeto libre) y no como clave nueva de primer nivel:
        las props de la ventana de cierre tienen esquema fijo y una clave de más la rompe.
        """
        res = super().get_closing_control_data()
        detalle = res.get('default_cash_details')
        if detalle:
            config = self.config_id
            detalle['yg_pase_activo'] = bool(config.yg_pase_destino_journal_id)
            detalle['yg_fondo_referencia'] = config.yg_pase_fondo_fijo
        return res

    def yg_declarar_pase(self, monto):
        """Lo llama la ventana de cierre justo antes de cerrar. Se puede llamar varias veces:
        si el cierre falla y el vendedor corrige el importe, vale la última declaración."""
        self.ensure_one()
        if self.state == 'closed':
            raise UserError(_('La caja %s ya está cerrada.', self.name))
        monto = self.currency_id.round(float(monto or 0.0))
        if float_compare(monto, 0.0, precision_rounding=self.currency_id.rounding) < 0:
            raise UserError(_('El importe enviado no puede ser negativo.'))
        self.sudo().write({'yg_pase_declarado': monto, 'yg_pase_declarado_ok': True})
        return True

    def close_session_from_ui(self, payment_method_closing={}):
        res = super().close_session_from_ui(payment_method_closing)
        # Sólo si el cierre terminó bien. El pase nunca frena el cierre: si falla, se revierte
        # sólo el pase (savepoint) y queda el aviso en el chatter de la sesión.
        if isinstance(res, dict) and res.get('status') and self.state == 'closed' and not self.yg_pase_efectivo_ids:
            try:
                with self.env.cr.savepoint():
                    self.env['yaguven.pase.efectivo']._yg_crear_desde_sesion(self)
            except Exception as e:  # noqa: BLE001 — a propósito: el cierre de caja no se frena
                _logger.exception('Pase de efectivo no generado para %s', self.name)
                self.sudo().message_post(body=_(
                    'No se generó el pase de efectivo a Tesorería: %s. El efectivo sigue en la caja; '
                    'se puede pasar a mano desde Conciliación bancaria.', e))
        return res
