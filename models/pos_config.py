from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class PosConfig(models.Model):
    _inherit = 'pos.config'

    # Vacíos por defecto (B.23): sin caja de destino, la caja cierra como siempre y no hay pase.
    yg_pase_destino_journal_id = fields.Many2one(
        'account.journal',
        string='Caja de destino del efectivo',
        domain="[('type', 'in', ('cash', 'bank')), ('company_id', '=', company_id)]",
        check_company=True,
        help='Al cerrar la caja, lo que el vendedor declara enviar sale en tránsito hacia '
             'esta caja. Tesorería confirma la recepción. Vacío: no se genera ningún pase.',
    )
    yg_pase_fondo_fijo = fields.Monetary(
        string='Fondo de referencia de la sucursal',
        currency_field='currency_id',
        help='Cambio que conviene dejar en la caja. Al cerrar, el sistema sugiere enviar lo contado '
             'menos este importe; el vendedor puede redondear y lo que no envía queda en la caja.',
    )

    @api.constrains('yg_pase_destino_journal_id', 'yg_pase_fondo_fijo')
    def _check_yg_pase(self):
        for config in self:
            if config.yg_pase_fondo_fijo < 0:
                raise ValidationError(_('El fondo fijo no puede ser negativo.'))
            destino = config.yg_pase_destino_journal_id
            if not destino:
                continue
            cash_journals = config.payment_method_ids.filtered(lambda pm: pm.type == 'cash').journal_id
            if destino in cash_journals:
                raise ValidationError(_(
                    'La caja de destino no puede ser la misma caja de efectivo de «%s».', config.name))


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    pos_yg_pase_destino_journal_id = fields.Many2one(
        related='pos_config_id.yg_pase_destino_journal_id', readonly=False)
    pos_yg_pase_fondo_fijo = fields.Monetary(
        related='pos_config_id.yg_pase_fondo_fijo', readonly=False)
