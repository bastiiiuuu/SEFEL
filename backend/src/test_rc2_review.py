import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal

from core import Store
from business_rules import ApplicationFacade


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name)/'review.sqlite3')
        with self.store.db:
            self.store.db.execute("INSERT INTO users(name,salt,digest,iterations,role) VALUES('owner',x'00',x'00',1000,'Cargo Mayor')")
        with self.store.db:self.store.db.execute("INSERT INTO installation_owner(id,account) VALUES(1,'owner')")
        self.store.actor = 'owner'

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def budget(self):
        rid=self.store.save_resource('', 'Recurso', 'Material', 'un', '0.49')
        iid=self.store.save_item('', 'Partida', 'Descripción', 'un')
        self.store.set_component(iid,rid,'1')
        bid=self.store.save_budget('', '2026-11-26', 'Obra', 'Cliente')
        self.store.add_line(bid,iid,'100')
        return bid

    def test_fractional_cost_and_bulk_totals(self):
        bid=self.budget()
        empty=self.store.save_budget('', '2026-11-26', 'Borrador sin cliente')
        self.assertEqual(self.store.total(bid), Decimal('49.00'))
        self.store.issue(bid)
        summaries={row['id']:row for row in self.store.budget_summaries()}
        self.assertEqual(Decimal(summaries[bid]['total']), self.store.total(bid))
        self.assertEqual(Decimal(summaries[empty]['total']), 0)
        with self.assertRaises(ValueError): self.store.issue(empty)

    def test_nonexistent_resource_never_reports_success(self):
        with self.assertRaisesRegex(ValueError,'ya no existe'):
            self.store.save_resource('X','Inexistente','Material','un','1',rid=999999)
        self.assertEqual(self.store.resources(), [])

    def test_failed_pdf_export_can_be_recovered(self):
        bid=self.budget()
        destination=Path(self.temp.name)/'budget.pdf'
        with patch('documents.os.replace',side_effect=OSError('Destino no disponible')):
            with self.assertRaisesRegex(ValueError,'ya está emitido'):
                ApplicationFacade(self.store).issue_document(bid,destination)
        self.assertEqual(self.store.budget(bid)['status'],'Emitido')
        canonical=self.store.document_bytes(bid)
        self.assertTrue(canonical.startswith(b'%PDF-'))
        ApplicationFacade(self.store).issue_document(bid,destination)
        self.assertEqual(destination.read_bytes(),canonical)
        self.assertEqual(self.store.total(bid),49)

    def test_expenses_and_commitments_require_approval(self):
        bid=self.budget();self.store.issue(bid)
        self.store.document_bytes(bid,b'%PDF-test');self.store.mark_sent(bid)
        pid=self.store.projects()[0]['id']
        with self.assertRaises(ValueError):self.store.add_expense(pid,'Material','2026-11-26','Anticipo','1')
        with self.assertRaises(ValueError):self.store.add_commitment(pid,'Material','Reserva','1')
        self.store.advance_project(pid,'Proyecto Aprobado')
        self.store.add_expense(pid,'Material','2026-11-26','Anticipo','1')
        self.store.add_commitment(pid,'Material','Reserva','1')
        self.assertEqual(self.store.cost_summary(pid)[0]['actual'],1)

    def test_draft_form_allows_no_clients(self):
        from app import App
        app=App(self.store)
        try:
            captured=[]
            app.form=lambda title,fields,save:captured.append((fields,save))
            app.budget_form()
            fields,save=captured[0]
            values={label:value for label,value,options in fields}
            values['Trabajo / proyecto *']='Sin cliente'
            save(values)
            self.assertEqual(self.store.budget(app.bid)['client'],'')
            self.assertIsNone(self.store.budget(app.bid)['client_id'])
        finally:app.destroy()

    def test_cancel_local_mode_does_not_open_database(self):
        from app import main
        with patch('sys.argv',['app.py','--data',str(Path(self.temp.name)/'other.sqlite3')]), patch('app.tk.Tk'), patch('app.messagebox.askyesno',return_value=False), patch('app.logging.basicConfig'), patch('app.Store') as constructor:
            main()
            constructor.assert_not_called()

    def test_local_business_download_excludes_accounts(self):
        import sqlite3
        from app import App
        from customtkinter import CTkButton
        self.budget()
        app=App(self.store);path=Path(self.temp.name)/'business.sqlite3'
        def descendants(widget):
            for child in widget.winfo_children():
                yield child
                yield from descendants(child)
        try:
            app.shell('Inicio')
            button=next(w for w in descendants(app) if isinstance(w,CTkButton) and w.cget('text')=='Respaldo de negocio')
            with patch('app.filedialog.asksaveasfilename',return_value=str(path)),patch('app.messagebox.showinfo'):
                button.invoke()
            db=sqlite3.connect(path)
            try:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM users').fetchone()[0],0)
                self.assertEqual(db.execute('SELECT COUNT(*) FROM audit').fetchone()[0],0)
                self.assertEqual(db.execute('SELECT COUNT(*) FROM budgets').fetchone()[0],1)
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            finally:db.close()
        finally:app.destroy()
