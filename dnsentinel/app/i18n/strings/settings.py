"""Settings page: account, password, system settings and the danger zone (factory reset)."""

STRINGS = {
    'settings.title': {'en': 'Settings', 'es': 'Configuración'},
    'settings.subtitle': {
        'en': 'Your account and, for admins, this DNSentinel installation.',
        'es': 'Tu cuenta y, para administradores, esta instalación de DNSentinel.',
    },
    'settings.save': {'en': 'Save changes', 'es': 'Guardar cambios'},

    # ── Account ──
    'settings.account.title': {'en': 'Account', 'es': 'Cuenta'},
    'settings.account.admin': {'en': 'Admin', 'es': 'Administrador'},
    'settings.account.current_password': {'en': 'Current password', 'es': 'Contraseña actual'},
    'settings.account.current_password_hint': {
        'en': 'Only needed to change your email address.',
        'es': 'Solo es necesaria para cambiar tu correo electrónico.',
    },

    # ── Password ──
    'settings.password.title': {'en': 'Password', 'es': 'Contraseña'},
    'settings.password.new': {'en': 'New password', 'es': 'Nueva contraseña'},
    'settings.password.repeat': {'en': 'Repeat the new password', 'es': 'Repite la nueva contraseña'},
    'settings.password.hint': {'en': 'At least {min} characters.', 'es': 'Al menos {min} caracteres.'},
    'settings.password.save': {'en': 'Change password', 'es': 'Cambiar contraseña'},

    # ── System (admins) ──
    'settings.system.title': {'en': 'System', 'es': 'Sistema'},
    'settings.system.description_html': {
        'en': 'Saved encrypted by the installer. Change them on the server with '
              '<code>python manage.py config edit</code>, then restart DNSentinel.',
        'es': 'Guardados cifrados por el instalador. Cámbialos en el servidor con '
              '<code>python manage.py config edit</code> y luego reinicia DNSentinel.',
    },
    'settings.system.database': {'en': 'Database', 'es': 'Base de datos'},
    'settings.system.db_user': {'en': 'Database user', 'es': 'Usuario de la base de datos'},
    'settings.system.config_dir': {'en': 'Settings folder', 'es': 'Carpeta de configuración'},
    'settings.system.secure_cookies': {'en': 'HTTPS-only cookies', 'es': 'Cookies solo por HTTPS'},
    'settings.system.sentinel_mode': {'en': 'Sentinel runs', 'es': 'El centinela se ejecuta'},
    'settings.system.sentinel_embedded': {'en': 'Inside the web app', 'es': 'Dentro de la aplicación web'},
    'settings.system.sentinel_service': {'en': 'As its own service', 'es': 'Como servicio propio'},
    'settings.system.tick': {'en': 'Sentinel tick', 'es': 'Intervalo del centinela'},
    'settings.system.seconds': {
        'en': {'one': '{count} second', 'other': '{count} seconds'},
        'es': {'one': '{count} segundo', 'other': '{count} segundos'},
    },
    'settings.system.accounts': {'en': 'Accounts', 'es': 'Cuentas'},

    # ── Danger zone ──
    'settings.reset.zone': {'en': 'Danger zone', 'es': 'Zona de peligro'},
    'settings.reset.zone_description': {
        'en': 'Cannot be undone.',
        'es': 'No se puede deshacer.',
    },
    'settings.reset.title': {'en': 'Factory reset', 'es': 'Restablecer de fábrica'},
    'settings.reset.text': {
        'en': 'Returns DNSentinel to a fresh install, as if it had just been deployed:',
        'es': 'Devuelve DNSentinel a una instalación nueva, como si se acabara de desplegar:',
    },
    'settings.reset.deletes_data': {
        'en': 'Deletes every account, zone, record, API token and sentinel setting from the database.',
        'es': 'Borra de la base de datos todas las cuentas, zonas, registros, tokens de API y ajustes del centinela.',
    },
    'settings.reset.deletes_config': {
        'en': 'Deletes the saved settings and their encryption key.',
        'es': 'Borra la configuración guardada y su clave de cifrado.',
    },
    'settings.reset.keeps_cloudflare': {
        'en': 'Your DNS records in Cloudflare are not touched.',
        'es': 'Tus registros DNS en Cloudflare no se tocan.',
    },
    'settings.reset.keeps_program': {
        'en': 'DNSentinel itself stays installed: the web installer opens again.',
        'es': 'El programa sigue instalado: se vuelve a abrir el instalador web.',
    },
    'settings.reset.type_word_html': {
        'en': 'Type <code>{word}</code> to confirm',
        'es': 'Escribe <code>{word}</code> para confirmar',
    },
    'settings.reset.button': {'en': 'Erase everything', 'es': 'Borrar todo'},
    'settings.reset.confirm_title': {'en': 'Erase everything?', 'es': '¿Borrar todo?'},
    'settings.reset.confirm_text': {
        'en': 'Every account and zone is deleted and DNSentinel goes back to the installer. This cannot be undone.',
        'es': 'Se borran todas las cuentas y zonas y DNSentinel vuelve al instalador. No se puede deshacer.',
    },
    'settings.reset.error.confirm': {
        'en': 'Type the word exactly as shown.',
        'es': 'Escribe la palabra exactamente como aparece.',
    },
    'settings.reset.flash.not_done': {
        'en': 'Nothing was erased: check the fields below.',
        'es': 'No se borró nada: revisa los campos de abajo.',
    },
    'settings.reset.done_title': {'en': 'DNSentinel was reset', 'es': 'DNSentinel fue restablecido'},
    'settings.reset.done_text': {
        'en': 'Everything was erased. Run the installer again to set it up.',
        'es': 'Se borró todo. Vuelve a ejecutar el instalador para configurarlo.',
    },
    'settings.reset.token_title': {'en': 'Your new install token', 'es': 'Tu nuevo token de instalación'},
    'settings.reset.token_text_html': {
        'en': 'It is shown only now. If you lose it, make another with <code>python manage.py install-token</code>.',
        'es': 'Solo se muestra ahora. Si lo pierdes, genera otro con <code>python manage.py install-token</code>.',
    },
    'settings.reset.copy_token': {'en': 'Copy token', 'es': 'Copiar token'},
    'settings.reset.open_installer': {'en': 'Open the installer', 'es': 'Abrir el instalador'},

    # ── Errors and messages ──
    'settings.error.name_required': {'en': 'Enter your name.', 'es': 'Ingresa tu nombre.'},
    'settings.error.email_invalid': {'en': 'Enter a valid email address.', 'es': 'Ingresa un correo electrónico válido.'},
    'settings.error.email_taken': {
        'en': 'Another account already uses this email address.',
        'es': 'Otra cuenta ya usa este correo electrónico.',
    },
    'settings.error.wrong_password': {'en': 'The password is not correct.', 'es': 'La contraseña no es correcta.'},
    'settings.error.password_short': {
        'en': 'The password is too short.',
        'es': 'La contraseña es demasiado corta.',
    },
    'settings.error.password_mismatch': {'en': 'The passwords do not match.', 'es': 'Las contraseñas no coinciden.'},
    'settings.flash.invalid': {'en': 'Nothing was saved: check the fields below.', 'es': 'No se guardó nada: revisa los campos de abajo.'},
    'settings.flash.account_saved': {'en': 'Account saved.', 'es': 'Cuenta guardada.'},
    'settings.flash.password_saved': {'en': 'Password changed.', 'es': 'Contraseña cambiada.'},
}
