"""
Εορτολόγιο Module για το ChatRF
============================
Αναγγέλλει τις εορτές της ημέρας μέσω TTS.
Η αναγγελία γίνεται όταν ο χρήστης πατήσει DTMF 8 και κάθε μέρα στις {morning_hour}:{morning_minute}.
Υποστηρίζει σταθερές ΚΑΙ κινητές εορτές.

Τοποθέτηση:
    modules/dtmf_eortologio.py
    data/databases/eortologio.json

Config (config.ini) - προαιρετικό:
    [Eortologio]
    json_path = data/databases/eortologio.json
    morning_hour   = 9    # ώρα αναγγελίας (0-23)
    morning_minute = 0    # λεπτό αναγγελίας
"""

import json
import os
from datetime import date, timedelta, datetime

from modules.base import DTMFModule, PeriodicModule

# Υπολογισμός Ορθόδοξου Πάσχα
def orthodox_easter(year: int) -> date:
    """
    Υπολογίζει την ημερομηνία του Ορθόδοξου Πάσχα.
    """
    a = year % 4
    b = year % 7
    c = year % 19
    d = (19 * c + 15) % 30
    e = (2 * a + 4 * b - d + 34) % 7
    month = (d + e + 114) // 31
    day   = ((d + e + 114) % 31) + 1
    julian = date(year, month, day)
    return julian + timedelta(days=13)

# Φόρτωση & επεξεργασία JSON
def load_eortologio(json_path: str) -> dict:
    with open(json_path, encoding="utf-8") as f:
        return json.load(f)

def get_names_for_date(data: dict, target: date) -> list:
    """
    Επιστρέφει ταξινομημένη λίστα εορταζόντων για δεδομένη ημερομηνία.

    Λογική κινητών εορτών:
    - Απλές κινητές (feasts): τοποθετούνται ακριβώς N ημέρες από το Πάσχα.
    - Δεσμευμένες κινητές (conditional_movable_feasts): έχουν σταθερή
      προεπιλεγμένη ημερομηνία, αλλά μεταφέρονται ΜΟΝΟ αν αυτή πέφτει
      μέσα στη Μεγάλη Εβδομάδα ή πριν το Πάσχα. Στην περίπτωση αυτή
      η σταθερή εγγραφή αγνοείται και χρησιμοποιείται μόνο η νέα ημερομηνία.
    """
    names = set()
    year   = target.year
    easter = orthodox_easter(year)

    fixed   = data["eortologio"]["fixed_feasts"]
    movable = data["eortologio"]["movable_feasts"]

    # Συγκεντρώνουμε ποιες σταθερές ημερομηνίες "καλύπτονται" από
    # δεσμευμένες κινητές εορτές που φέτος μεταφέρονται,
    # ώστε να μην τις μετρήσουμε δύο φορές.
    suppressed_fixed = set()  # set of (month, day) που αγνοούνται ως σταθερές

    conditional_results = []  # (check_date, names) για κάθε δεσμευμένη εορτή

    for feast in movable.get("conditional_movable_feasts", []):
        dm, dd     = feast["default_fixed_date"].split("-")
        fixed_date = date(year, int(dm), int(dd))

        if fixed_date < easter:
            # Η σταθερή ημερομηνία πέφτει πριν το Πάσχα -> μεταφορά
            check_date = easter + timedelta(days=feast["moved_to_days_from_easter"])
            # Αφαιρούμε τη σταθερή ημερομηνία από το fixed_feasts
            suppressed_fixed.add((fixed_date.month, fixed_date.day))
        else:
            # Παραμένει στη σταθερή ημερομηνία
            check_date = fixed_date

        conditional_results.append((check_date, feast.get("celebrating_names", [])))

    # Σταθερές εορτές (εξαιρώντας τις suppressed)
    month_key = f"{target.month:02d}"
    day_key   = f"{target.day:02d}"

    if (target.month, target.day) not in suppressed_fixed:
        for name in fixed.get(month_key, {}).get(day_key, []):
            names.add(name)

    # Απλές κινητές εορτές
    for feast in movable["feasts"]:
        feast_date = easter + timedelta(days=feast["days_from_easter"])
        if feast_date == target:
            for name in feast.get("celebrating_names", []):
                names.add(name)

    # Δεσμευμένες κινητές εορτές
    for check_date, celebrating_names in conditional_results:
        if check_date == target:
            for name in celebrating_names:
                names.add(name)

    return sorted(names)

# Δόμηση αναγγελίας
MONTHS_GR = {
    1: "Ιανουαρίου", 2: "Φεβρουαρίου", 3: "Μαρτίου",
    4: "Απριλίου",   5: "Μαΐου",        6: "Ιουνίου",
    7: "Ιουλίου",    8: "Αυγούστου",    9: "Σεπτεμβρίου",
    10: "Οκτωβρίου", 11: "Νοεμβρίου",  12: "Δεκεμβρίου",
}

def build_announcement(names: list, target: date) -> str:
    day       = target.day
    month_str = MONTHS_GR[target.month]

    if not names:
        return (
            f"Σήμερα {day} {month_str} δεν υπάρχει καταχωρημένη εορτή "
            f"στο εορτολόγιο."
        )

    if len(names) == 1:
        names_str, verb = names[0], "γιορτάζει"
    elif len(names) == 2:
        names_str, verb = f"{names[0]} και {names[1]}", "γιορτάζουν"
    else:
        names_str = ", ".join(names[:-1]) + f" και {names[-1]}"
        verb = "γιορτάζουν"

    return (
        f"Σήμερα {day} {month_str} {verb}: {names_str}. "
        f"Χρόνια πολλά σε όλους τους εορτάζοντες!"
    )

# DTMF Module
class EortologioModule(DTMFModule):
    """
    Αναγγέλλει τις εορτές της ημέρας όταν ο χρήστης πατήσει DTMF 8.
    Φορτώνει δεδομένα από data/databases/eortologio.json.
    Υποστηρίζει σταθερές και κινητές εορτές (Πάσχα).
    """

    name        = "Εορτολόγιο"
    version     = "2.1.0"
    description = "Αναγγέλλει ποιοι γιορτάζουν σήμερα (Ορθόδοξο εορτολόγιο)"
    enabled     = True

    dtmf_command        = '8'
    requires_rate_limit = True

    def initialize(self):
        json_path = self.config.config.get(
            'Eortologio', 'json_path', fallback='data/databases/eortologio.json'
        )
        if not os.path.isfile(json_path):
            self.logger.error(
                f"Δεν βρέθηκε το εορτολόγιο στο '{json_path}'. "
                f"Τοποθέτησε το eortologio.json στο data/databases/."
            )
            self.enabled = False
            return
        try:
            self._data = load_eortologio(json_path)
            self.logger.info(f"Εορτολόγιο φορτώθηκε από '{json_path}'.")
        except Exception as e:
            self.logger.error(f"Σφάλμα φόρτωσης εορτολογίου: {e}")
            self.enabled = False

    def handle_command(self):
        flag_name = self.repeater.module_manager._create_flag_name(self.name)
        self.repeater.module_manager.set_flag(flag_name)

    def can_execute(self):
        return not self.repeater.ai_mode_running

    def execute(self):
        try:
            today = date.today()
            names = get_names_for_date(self._data, today)
            text  = build_announcement(names, today)
            self.logger.info(f"Εορτολόγιο: {text}")
            self.repeater.speak_with_piper(text)
        except Exception as e:
            self.logger.error(f"Εορτολόγιο σφάλμα: {e}")
            self.repeater.speak_with_piper("Σφάλμα κατά την ανάκτηση εορτολογίου.")

    def cleanup(self):
        pass

# Periodic Module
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
