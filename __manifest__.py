{
    "name": "Pase de efectivo de sucursal a Tesorería",
    "version": "20.0.1.1.0",
    "summary": "Al cerrar la caja, el efectivo sale en tránsito hacia la caja de destino y Tesorería confirma lo recibido",
    "description": """
Al cerrar la caja de una sucursal, el vendedor declara cuánto manda a Tesorería (el sistema
sugiere lo contado menos el fondo de referencia, y él puede redondear). Eso sale de la caja hacia la cuenta de transferencia de liquidez de la compañía y queda
como «pase en tránsito».

Tesorería confirma la recepción cargando el importe que efectivamente recibió: ahí entra en la
caja de destino desde la misma cuenta. Si lo recibido difiere de lo enviado, la diferencia queda
en la cuenta de transferencia, visible en el pase, hasta que alguien la resuelva (no se registra
sola como pérdida).

- Lo que no se manda queda en la caja y es la apertura del día siguiente (10/12/2026).
- Caja de destino y fondo de referencia se configuran en cada caja; vacíos, la caja funciona como siempre.
- Un pase por sesión como máximo.
- Si falta configuración, el cierre de caja NO se frena: se deja aviso en el chatter de la sesión.

Diseño acordado con el usuario el 04/11/2026 (opción «a» para las diferencias).
""",
    "author": "Yagüven C.G.",
    "website": "https://yaguven.com",
    "category": "Point of Sale",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "account"],
    "data": [
        "security/pase_efectivo_groups.xml",
        "security/ir.access.csv",
        "views/pase_efectivo_views.xml",
        "views/pos_config_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "yaguven_pase_efectivo/static/src/js/closing_popup_pase.js",
            "yaguven_pase_efectivo/static/src/xml/closing_popup_pase.xml",
        ],
    },
    "installable": True,
    "application": False,
}
