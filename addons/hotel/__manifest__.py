{
    'name': 'Hotel',
    'version': '1.0',
    'category': 'Sales/Hotel',
    'summary': 'Manajemen kamar, tarif, dan reservasi hotel.',
    'description': """
Modul Hotel: manajemen tipe kamar, kamar, rate plan (musim akhir pekan),
reservasi, dan malam. Aturan varian A: reservasi yang mencakup malam Sabtu
wajib minimal 2 malam.
    """,
    'author': 'HotelPro',
    'license': 'LGPL-3',
    'depends': ['base', 'account', 'l10n_id'],
    'data': [
        'security/groups.xml',
        'security/ir.model.access.csv',
        'views/room_type_views.xml',
        'views/room_views.xml',
        'views/rate_plan_views.xml',
        'views/night_views.xml',
        'views/reservation_views.xml',
        'views/menus.xml',
        'views/night_audit_views.xml',
        'data/sequence.xml',
        'data/account_data.xml',
    ],
    'demo': ['data/demo_data.xml'],
    'installable': True,
    'application': True,
}
