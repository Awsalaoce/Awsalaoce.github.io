import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.security import HTTPBasicCredentials
from sqlmodel import Session, SQLModel, create_engine

from app import main
from app.models import Besok


class AppBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self.temp_dir.name) / "test.db"
        self.engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False},
        )
        SQLModel.metadata.create_all(self.engine)
        with Session(self.engine) as session:
            visit = Besok(regnr="ABC123", kund_telefon="0700000000", anteckningar="Innan")
            session.add(visit)
            session.commit()
            session.refresh(visit)
            self.visit_id = visit.id

    def tearDown(self):
        self.engine.dispose()
        self.temp_dir.cleanup()

    def test_visit_details_are_saved(self):
        with patch.object(main, "engine", self.engine):
            response = main.spara_detaljer(self.visit_id, "070 123 45 67", "Repa på dörren")

        self.assertEqual(response.status_code, 303)
        with Session(self.engine) as session:
            visit = session.get(Besok, self.visit_id)
            self.assertEqual(visit.kund_telefon, "070 123 45 67")
            self.assertEqual(visit.anteckningar, "Repa på dörren")

    def test_invalid_phone_is_rejected_without_saving(self):
        with patch.object(main, "engine", self.engine):
            with self.assertRaises(HTTPException) as error:
                main.spara_detaljer(self.visit_id, "call me", "Ändra inte")

        self.assertEqual(error.exception.status_code, 400)
        with Session(self.engine) as session:
            visit = session.get(Besok, self.visit_id)
            self.assertEqual(visit.kund_telefon, "0700000000")
            self.assertEqual(visit.anteckningar, "Innan")

    def test_production_requires_password_configuration(self):
        with patch.dict(os.environ, {"RENDER": "true"}, clear=True):
            with self.assertRaises(HTTPException) as error:
                main.autentisera(None)

        self.assertEqual(error.exception.status_code, 503)

    def test_configured_password_authenticates(self):
        correct = HTTPBasicCredentials(username="owner", password="secret")
        incorrect = HTTPBasicCredentials(username="owner", password="wrong")
        with patch.dict(os.environ, {"LBT_APP_PASSWORD": "secret"}, clear=True):
            self.assertIsNone(main.autentisera(correct))
            with self.assertRaises(HTTPException) as error:
                main.autentisera(incorrect)

        self.assertEqual(error.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()
