"""
Εορτολόγιο Periodic Module για ChatRF
======================================
Αυτόματη πρωινή αναγγελία εορτών.
Εξαρτάται από το dtmf_eortologio.py (κοινές συναρτήσεις).

Τοποθέτηση: modules/periodic_eortologio.py

Config (config.ini):
    [Eortologio]
    json_path      = data/databases/eortologio.json
    morning_hour   = 9    # ώρα αναγγελίας (0-23)
    morning_minute = 0    # λεπτό αναγγελίας
"""

from datetime import date, datetime
from modules.base import PeriodicModule

try:
    from modules.dtmf_eortologio import (
        load_eortologio, get_names_for_date, build_announcement
    )
    _IMPORT_OK = True
except ImportError:
    _IMPORT_OK = False


class EortologioPeriodic(PeriodicModule):
    """
    Ελέγχει κάθε λεπτό αν είναι η ώρα αναγγελίας
    και αναγγέλλει τις εορτές μία φορά την ημέρα.
    """

    name        = "Εορτολόγιο Πρωινό"
    version     = "2.0.0"
    description = "Πρωινή αυτόματη αναγγελία εορτών ημέρας"

    interval_seconds = 60
    run_immediately  = False
    wait_for_silence = True

    def initialize(self):
        if not _IMPORT_OK:
            self.logger.error(
                "periodic_eortologio: δεν βρέθηκε το dtmf_eortologio.py"
                "τοποθέτησε και τα δύο modules στον φάκελο modules/."
            )
            self.enabled = False
            return

        json_path = self.config.config.get(
            'Eortologio', 'json_path', fallback='data/databases/eortologio.json'
        )
        try:
            self._data = load_eortologio(json_path)
        except Exception as e:
            self.logger.error(f"Σφάλμα φόρτωσης εορτολογίου: {e}")
            self.enabled = False
            return

        self._morning_hour   = self.config.config.getint('Eortologio', 'morning_hour',   fallback=9)
        self._morning_minute = self.config.config.getint('Eortologio', 'morning_minute', fallback=0)
        self._last_announced = None

        self.logger.info(
            f"Πρωινή αναγγελία ορίστηκε στις "
            f"{self._morning_hour:02d}:{self._morning_minute:02d}."
        )

    def execute(self):
        now   = datetime.now()
        today = date.today()

        if (
            now.hour   == self._morning_hour
            and now.minute == self._morning_minute
            and self._last_announced != today
        ):
            try:
                names = get_names_for_date(self._data, today)
                text  = build_announcement(names, today)
                self.logger.info(f"Πρωινή αναγγελία: {text}")
                self.repeater.speak_with_piper(text)
                self._last_announced = today
            except Exception as e:
                self.logger.error(f"Σφάλμα πρωινής αναγγελίας: {e}")
