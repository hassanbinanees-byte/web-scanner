from .saya        import scrape as scrape_saya
from .khaadi      import scrape as scrape_khaadi
from .gul_ahmed   import scrape as scrape_gul_ahmed
from .sapphire    import scrape as scrape_sapphire
from .alkaram     import scrape as scrape_alkaram
from .limelight   import scrape as scrape_limelight
from .j_dot       import scrape as scrape_j_dot
from .edenrobe    import scrape as scrape_edenrobe
# Footwear brands
from .bata        import scrape as scrape_bata
from .stylo       import scrape as scrape_stylo
from .insignia    import scrape as scrape_insignia
from .ecs         import scrape as scrape_ecs
from .borjan      import scrape as scrape_borjan
from .ndure       import scrape as scrape_ndure
from .metro_shoes import scrape as scrape_metro_shoes
from .servis      import scrape as scrape_servis

# Toy brands
from .toynix        import scrape as scrape_toynix
from .toyzone       import scrape as scrape_toyzone
from .onetoystore   import scrape as scrape_onetoystore
from .kidzmartpk    import scrape as scrape_kidzmartpk
from .khanaan       import scrape as scrape_khanaan
from .toygenix      import scrape as scrape_toygenix
from .thetoyfactory import scrape as scrape_thetoyfactory
from .joystory      import scrape as scrape_joystory
from .planetjunior  import scrape as scrape_planetjunior

SCRAPERS = {
    # Fashion / clothing
    "saya":          scrape_saya,
    "khaadi":        scrape_khaadi,
    "gul_ahmed":     scrape_gul_ahmed,
    "sapphire":      scrape_sapphire,
    "alkaram":       scrape_alkaram,
    "limelight":     scrape_limelight,
    "j_dot":         scrape_j_dot,
    "edenrobe":      scrape_edenrobe,
    # Footwear
    "bata":          scrape_bata,
    "stylo":         scrape_stylo,
    "insignia":      scrape_insignia,
    "ecs":           scrape_ecs,
    "borjan":        scrape_borjan,
    "ndure":         scrape_ndure,
    "metro_shoes":   scrape_metro_shoes,
    "servis":        scrape_servis,
    # Toys
    "toynix":        scrape_toynix,
    "toyzone":       scrape_toyzone,
    "onetoystore":   scrape_onetoystore,
    "kidzmartpk":    scrape_kidzmartpk,
    "khanaan":       scrape_khanaan,
    "toygenix":      scrape_toygenix,
    "thetoyfactory": scrape_thetoyfactory,
    "joystory":      scrape_joystory,
    "planetjunior":  scrape_planetjunior,
}
