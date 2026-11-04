{
    "name": "Pase de efectivo de sucursal a Tesorería",
    "version": "20.0.1.0.0",
    "summary": "Al cerrar la caja, el efectivo sale en tránsito hacia la caja de destino y Tesorería confirma lo recibido",
    "description": """
Al cerrar la caja de una sucursal, el efectivo contado (menos el fondo fijo que queda en la
sucursal) sale de la caja hacia la cuenta de transferencia de liquidez de la compañía y queda
como «pase en tránsito».

Tesorería confirma la recepción cargando el importe que efectivamente recibió: ahí entra en la
caja de destino desde la misma cuenta. Si lo recibido difiere de lo enviado, la diferencia queda
en la cuenta de transferencia, visible en el pase, hasta que alguien la resuelva (no se registra
sola como pérdida).

- Caja de destino y fondo fijo se configuran en cada caja; vacíos, la caja funciona como siempre.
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
    "installable": True,
    "application": False,
}
