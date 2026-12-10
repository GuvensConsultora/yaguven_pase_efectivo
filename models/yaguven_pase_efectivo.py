from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import float_compare, float_is_zero

GRUPO_TESORERIA = 'yaguven_pase_efectivo.group_pase_tesoreria'


class YaguvenPaseEfectivo(models.Model):
    """Pase de efectivo de una caja de sucursal a la caja de destino (Tesorería).

    Asiento al ENVIAR (cierre de caja):   caja origen  ->  cuenta de transferencia de liquidez
    Asiento al RECIBIR (Tesorería):       cuenta de transferencia  ->  caja destino
    Lo enviado y no recibido queda en la cuenta de transferencia (diferencia visible en el pase).
    """
    _name = 'yaguven.pase.efectivo'
    _description = 'Pase de efectivo de sucursal a Tesorería'
    _inherit = ['mail.thread']
    _order = 'fecha_envio desc, id desc'
    _check_company_auto = True

    name = fields.Char(string='Pase', required=True, readonly=True)
    state = fields.Selection([
        ('transito', 'En tránsito'),
        ('recibido', 'Recibido'),
        ('recibido_dif', 'Recibido con diferencia'),
    ], string='Estado', default='transito', required=True, readonly=True, tracking=True)

    company_id = fields.Many2one('res.company', required=True, readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    session_id = fields.Many2one('pos.session', string='Sesión de caja', required=True,
                                 readonly=True, ondelete='restrict', check_company=True)
    config_id = fields.Many2one(related='session_id.config_id', string='Caja', store=True)
    origen_journal_id = fields.Many2one('account.journal', string='Desde', required=True,
                                        readonly=True, check_company=True)
    destino_journal_id = fields.Many2one('account.journal', string='Hacia', required=True,
                                         readonly=True, check_company=True)

    monto_enviado = fields.Monetary(string='Enviado', required=True, readonly=True)
    monto_recibido = fields.Monetary(string='Recibido', tracking=True,
                                     help='Lo que Tesorería contó al recibir.')
    diferencia = fields.Monetary(string='Diferencia', compute='_compute_diferencia', store=True,
                                 help='Enviado menos recibido. Queda en la cuenta de transferencia '
                                      'de liquidez hasta que se resuelva.')

    fecha_envio = fields.Datetime(string='Enviado el', required=True, readonly=True)
    enviado_por_id = fields.Many2one('res.users', string='Enviado por', readonly=True)
    fecha_recepcion = fields.Datetime(string='Recibido el', readonly=True)
    recibido_por_id = fields.Many2one('res.users', string='Recibido por', readonly=True)

    st_line_salida_id = fields.Many2one('account.bank.statement.line', string='Salida', readonly=True)
    st_line_entrada_id = fields.Many2one('account.bank.statement.line', string='Entrada', readonly=True)

    _session_uniq = models.Constraint(
        'unique(session_id)',
        'Esta sesión de caja ya tiene su pase de efectivo.',
    )

    @api.depends('state', 'monto_enviado', 'monto_recibido')
    def _compute_diferencia(self):
        for pase in self:
            pase.diferencia = pase.monto_enviado - pase.monto_recibido if pase.state != 'transito' else 0.0

    # ------------------------------------------------------------------ envío

    @api.model
    def _yg_crear_desde_sesion(self, session):
        """Crea el pase y la salida de la caja de origen. Devuelve el pase o False si no corresponde.

        Lanza UserError ante configuración incompleta: quien llama decide no frenar el cierre.
        """
        config = session.config_id
        destino = config.yg_pase_destino_journal_id
        if not destino:
            return False
        cash_pm = config._get_cash_payment_method()
        if not cash_pm:
            return False
        statement = session.bank_statement_id
        contado = statement.balance_end_real if statement else 0.0
        rounding = session.currency_id.rounding
        aviso = ''
        if session.yg_pase_declarado_ok:
            # Desde 10/12/2026: se manda lo que el vendedor declaró (puede redondear para quedarse
            # con cambio). Lo que no manda queda en la caja y es la apertura del día siguiente.
            monto = session.currency_id.round(session.yg_pase_declarado)
            if float_compare(monto, contado, precision_rounding=rounding) > 0:
                # La ventana de cierre no lo deja pasar; si igual llega, nunca se saca más de lo contado.
                aviso = _(' Declaró %(dec)s, más que lo contado: se envió lo contado.', dec=monto)
                monto = session.currency_id.round(contado)
            origen = _('declarado por el vendedor')
        else:
            # Sin declaración (punto de venta con la versión anterior en pantalla): cálculo de siempre.
            monto = session.currency_id.round(contado - config.yg_pase_fondo_fijo)
            origen = _('contado menos fondo de referencia, sin declaración del vendedor')
        if float_compare(monto, 0.0, precision_rounding=rounding) <= 0:
            return False
        cuenta = session.company_id.transfer_account_id
        if not cuenta:
            raise UserError(_('La compañía no tiene configurada la cuenta de transferencia de liquidez.'))

        nombre = _('Pase %(sesion)s → %(destino)s', sesion=session.name, destino=destino.name)
        # La fecha nunca puede quedar ANTES del último movimiento de la sesión: el saldo con el que
        # abre la próxima caja (current_statement_balance) parte del último extracto y sólo suma los
        # renglones sueltos con índice posterior, y el índice empieza por la fecha. Una salida con
        # fecha anterior quedaría fuera y la caja abriría con la plata ya enviada.
        fecha = max([fields.Date.context_today(self)] + (statement.line_ids.mapped('date') if statement else []))
        salida = self.env['account.bank.statement.line'].sudo().with_context(no_retrieve_partner=True).create({
            'journal_id': cash_pm.journal_id.id,
            'company_id': session.company_id.id,
            'date': fecha,
            'amount': -monto,
            'payment_ref': _('%s (en tránsito)', nombre),
            'counterpart_account_id': cuenta.id,
        })
        pase = self.sudo().create({
            'name': nombre,
            'company_id': session.company_id.id,
            'session_id': session.id,
            'origen_journal_id': cash_pm.journal_id.id,
            'destino_journal_id': destino.id,
            'monto_enviado': monto,
            'fecha_envio': fields.Datetime.now(),
            'enviado_por_id': self.env.uid,
            'st_line_salida_id': salida.id,
        })
        pase.message_post(body=_(
            'Enviado al cerrar la caja: %(monto)s %(moneda)s (%(origen)s). Contado %(contado)s, '
            'queda en la caja %(queda)s, fondo de referencia %(fondo)s.%(aviso)s',
            monto=monto, moneda=session.currency_id.name, origen=origen, contado=contado,
            queda=session.currency_id.round(contado - monto), fondo=config.yg_pase_fondo_fijo, aviso=aviso))
        return pase

    # -------------------------------------------------------------- recepción

    def action_confirmar_recepcion(self):
        if not self.env.user.has_group(GRUPO_TESORERIA):
            raise AccessError(_('Sólo Tesorería puede confirmar la recepción de un pase de efectivo.'))
        for pase in self:
            if pase.state != 'transito':
                raise UserError(_('El pase %s ya fue recibido.', pase.name))
            rounding = pase.currency_id.rounding
            if float_compare(pase.monto_recibido, 0.0, precision_rounding=rounding) <= 0:
                raise UserError(_('Cargá el importe recibido antes de confirmar el pase %s.', pase.name))
            cuenta = pase.company_id.transfer_account_id
            if not cuenta:
                raise UserError(_('La compañía no tiene configurada la cuenta de transferencia de liquidez.'))
            entrada = self.env['account.bank.statement.line'].sudo().with_context(no_retrieve_partner=True).create({
                'journal_id': pase.destino_journal_id.id,
                'company_id': pase.company_id.id,
                'date': fields.Date.context_today(self),
                'amount': pase.monto_recibido,
                'payment_ref': _('%s (recibido)', pase.name),
                'counterpart_account_id': cuenta.id,
            })
            hay_dif = not float_is_zero(pase.monto_enviado - pase.monto_recibido, precision_rounding=rounding)
            pase.write({
                'state': 'recibido_dif' if hay_dif else 'recibido',
                'fecha_recepcion': fields.Datetime.now(),
                'recibido_por_id': self.env.uid,
                'st_line_entrada_id': entrada.id,
            })
            if hay_dif:
                pase.message_post(body=_(
                    'Recibido con diferencia: enviado %(env)s, recibido %(rec)s. La diferencia de %(dif)s '
                    'queda en la cuenta %(cta)s hasta que se resuelva.',
                    env=pase.monto_enviado, rec=pase.monto_recibido, dif=pase.diferencia, cta=cuenta.display_name))
        return True
