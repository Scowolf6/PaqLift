"""Locale de la fenêtre. Les messages des gestionnaires externes restent bruts."""
language = "fr"


def set_language(code):
    global language
    language = "en" if code == "en" else "fr"


def t(fr, en):
    return en if language == "en" else fr


_CAPTIONS = {
    'Applications APT et lanceurs personnels. Le signe ≈ indique une date estimée.': 'APT apps and personal launchers. The ≈ symbol indicates an estimated date.',
    'Ensemble des paquets installés, y compris les dépendances.': 'All installed packages, including dependencies.',
    'Paquets qui occupent au moins 50 Mio chacun.': 'Packages taking up at least 50 MiB each.',
    'Paquets marqués comme manuels par APT, y compris certains logiciels préinstallés.': 'Packages marked as manual by APT, including some preinstalled software.',
    'Composants partagés par plusieurs logiciels.': 'Components shared by multiple applications.',
    'Composants d’administration, paquets protégés et noyaux.': 'Administrative components, protected packages and kernels.',
    'Dépendances proposées au retrait par APT. Vérifiez leur usage avant toute décision.': 'Dependencies APT suggests removing. Review their use before proceeding.',
    'Fichiers de configuration système de paquets déjà retirés.': 'System configuration files from previously removed packages.',
    'Dépendances inutilisées': 'Unused dependencies',
    'Configurations restantes': 'Remaining settings',
    'Tous les paquets': 'All packages',
    'Volumineux': 'Large packages',
    'Manuels': 'Manual',
    'Bibliothèques': 'Libraries',
    'Système': 'System',
    'Dépendances': 'Dependencies',
    'Configurations': 'Settings',
}


def caption(value):
    return _CAPTIONS.get(value, value) if language == "en" else value
