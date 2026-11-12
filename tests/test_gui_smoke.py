"""Opens every screen for every role. Skipped when no display is available."""
from __future__ import annotations

import unittest
from unittest import mock

from app import services
from app.tables import TABLES

from . import DEMO_PASSWORD, ensure_database

try:
    import tkinter as tk
except ImportError:  # Python built without Tk
    tk = None

EXPECTED_TABS = {
    "Kevin": ["Projects", "Resources", "Suppliers", "Orders", "Equipment", "Initial Reports",
              "Maintenance", "Technical Records", "Audit Exports"],
    "Syed": ["Projects", "Resources", "Suppliers", "Orders", "Equipment"],
    "Darryl": ["Projects", "Resources", "Suppliers", "Orders", "Equipment", "Initial Reports",
               "Maintenance", "Technical Records", "Audit Exports", "Employees"],
    "Nadia Lim": ["Audit Exports"],
}


def fail_on_popup(*args, **kwargs):
    raise AssertionError(f"Unexpected message box: {args[1:] or kwargs}")


class GuiSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if tk is None:
            raise unittest.SkipTest("Tkinter is not installed")
        ensure_database()
        try:
            from app.gui.app import App

            cls.app = App()
        except tk.TclError as exc:
            raise unittest.SkipTest(f"No display available: {exc}")
        cls.app.update()

    @classmethod
    def tearDownClass(cls):
        cls.app.destroy()

    def test_each_role_sees_its_tabs_with_data(self):
        with mock.patch("tkinter.messagebox.showerror", fail_on_popup), \
                mock.patch("tkinter.messagebox.showwarning", fail_on_popup):
            for name, expected in EXPECTED_TABS.items():
                self.app.show_main(services.authenticate(name, DEMO_PASSWORD))
                notebook = self.app._screen.notebook
                titles = [notebook.tab(tab, "text") for tab in notebook.tabs()]
                self.assertEqual(titles, expected, name)
                for tab in notebook.tabs():
                    notebook.select(tab)
                    self.app.update()
                    widget = notebook.nametowidget(tab)
                    widget.refresh()
                    self.assertTrue(widget.tree.get_children(), f"{name}: empty tab")
            self.app.show_login()
            self.app.update()

    def test_buttons_follow_the_role(self):
        from app.gui.table_tab import TableTab

        engineer = services.authenticate("Kevin", DEMO_PASSWORD)
        scrum_master = services.authenticate("Syed", DEMO_PASSWORD)
        equipment = TABLES["Equipment"]
        self.assertTrue(TableTab(self.app, equipment, engineer).can_create)
        self.assertFalse(TableTab(self.app, equipment, scrum_master).can_create)
        self.assertTrue(TableTab(self.app, TABLES["SupplyOrder"], scrum_master).can_delete)

    def test_form_validates_and_converts_input(self):
        from app import crud
        from app.gui.widgets import FormDialog

        engineer = services.authenticate("Kevin", DEMO_PASSWORD)
        table = TABLES["MaintenanceRecord"]
        lookups = {"equipment": crud.load_lookup("equipment"),
                   "engineer": crud.load_lookup("engineer")}

        form = FormDialog(self.app, "Add", table.columns, lookups, user=engineer)
        with self.assertRaises(ValueError):  # no equipment chosen, no description
            form.collect()
        form.destroy()

        row = crud.get_row(table, 1)
        form = FormDialog(self.app, "Edit", table.columns, lookups, initial=row,
                          editing=True, user=engineer)
        self.assertEqual(form.collect(), {column.name: row[column.name]
                                          for column in table.columns})
        form.destroy()

    def test_maintenance_tab_shows_health_and_the_selected_job(self):
        from app.gui.maintenance_tab import MaintenanceTab

        tab = MaintenanceTab(self.app, services.authenticate("Kevin", DEMO_PASSWORD))
        tab.refresh()
        health = {tab.health_tree.set(item, "name"): tab.health_tree.set(item, "health")
                  for item in tab.health_tree.get_children()}
        self.assertEqual(health["Piston Rod PR-0007"], "Good")
        self.assertEqual(health["Blade Blank TB-0101"], "Out of Service")
        self.assertEqual(health["Seal Ring Lot SR-03"], "Not serviced yet")
        everything = len(tab.tree.get_children())

        tab.health_tree.selection_set("5")  # Piston Rod PR-0007
        tab._apply_filter()
        self.assertEqual(sorted(tab.tree.get_children()), ["4", "5"])
        self.assertEqual(tab.records.add_defaults, {"EquipmentID": 5})

        tab.tree.selection_set("4")
        tab._show_detail()
        detail = tab.detail.get("1.0", "end")
        for expected in ("Piston Rod PR-0007", "Rod wiper seal", "wiper seal had hardened",
                         "Replaced the rod wiper seal", "Fair"):
            self.assertIn(expected, detail)

        tab.show_all()
        self.assertEqual(len(tab.tree.get_children()), everything)
        tab.destroy()

    def test_equipment_tab_shows_current_health(self):
        from app.gui.main_window import MainFrame

        frame = MainFrame(self.app, services.authenticate("Syed", DEMO_PASSWORD), lambda: None)
        tab = next(frame.notebook.nametowidget(item) for item in frame.notebook.tabs()
                   if frame.notebook.tab(item, "text") == "Equipment")
        tab.refresh()
        self.assertEqual(tab.tree.set("5", "CurrentHealth"), "Good")
        self.assertEqual(tab.tree.set("6", "CurrentHealth"), "Not serviced yet")
        frame.destroy()

    def test_locked_field_is_left_out_when_editing(self):
        from app import crud
        from app.gui.widgets import FormDialog

        table = TABLES["SupplyResources"]
        row = crud.get_row(table, 1)
        form = FormDialog(self.app, "Edit", table.columns,
                          {"project": crud.load_lookup("project")}, initial=row, editing=True)
        self.assertNotIn("ChemicalComposition", form.collect())
        form.destroy()


if __name__ == "__main__":
    unittest.main()
