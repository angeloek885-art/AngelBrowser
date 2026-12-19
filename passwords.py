import base64, csv, ctypes, json, os
from ctypes import wintypes
from pathlib import Path
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QHBoxLayout, QHeaderView,
    QLabel, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout
)

class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

def _dpapi_protect(text: str) -> str:
    raw = text.encode("utf-8")
    in_blob = DATA_BLOB(len(raw), ctypes.create_string_buffer(raw, len(raw)))
    out_blob = DATA_BLOB()
    if ctypes.windll.crypt32.CryptProtectData(ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)):
        res = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        ctypes.windll.kernel32.LocalFree(out_blob.pbData)
        return base64.b64encode(res).decode("ascii")
    return base64.b64encode(raw).decode("ascii")

def _dpapi_unprotect(b64: str) -> str:
    raw = base64.b64decode(b64.encode("ascii"))
    in_blob = DATA_BLOB(len(raw), ctypes.create_string_buffer(raw, len(raw)))
    out_blob = DATA_BLOB()
    if ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)):
        res = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        ctypes.windll.kernel32.LocalFree(out_blob.pbData)
        return res.decode("utf-8", errors="replace")
    return raw.decode("utf-8", errors="replace")

class PasswordManagerDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("AngelBrowser — Менеджер паролей")
        self.resize(740, 460)
        self.setStyleSheet("background:#18151c; color:#f3e8ee; font-family:'Segoe UI';")
        self.db_path = Path(os.environ.get("LOCALAPPDATA", "")) / "AngelBrowser" / "passwords_vault.json"
        self.items = self._load()

        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        info = QLabel("Пароли защищены системным шифрованием Windows (DPAPI)")
        info.setStyleSheet("color:#9f8d99; font-size:12px;")
        top.addWidget(info)
        top.addStretch()
        imp_btn = QPushButton("📥 Импорт из CSV")
        imp_btn.setStyleSheet("background:#e887a8; color:#18151c; font-weight:700; border-radius:8px; padding:6px 14px;")
        imp_btn.clicked.connect(self.import_csv)
        top.addWidget(imp_btn)
        layout.addLayout(top)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Сайт / URL", "Логин", "Пароль"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setStyleSheet("QTableWidget{background:#221e28; border:1px solid #3d3347; border-radius:8px;} QHeaderView::section{background:#2b2533; color:#f3e8ee; padding:6px; border:0;}")
        layout.addWidget(self.table)

        bottom = QHBoxLayout()
        copy_btn = QPushButton("Скопировать пароль")
        copy_btn.setStyleSheet("background:#2b2533; border:1px solid #3d3347; border-radius:8px; padding:6px 12px;")
        copy_btn.clicked.connect(self.copy_selected)
        del_btn = QPushButton("Удалить")
        del_btn.setStyleSheet("background:#d95b76; color:#fff; border:0; border-radius:8px; padding:6px 12px;")
        del_btn.clicked.connect(self.delete_selected)
        bottom.addWidget(copy_btn)
        bottom.addWidget(del_btn)
        bottom.addStretch()
        layout.addLayout(bottom)
        self._refresh()

    def _load(self):
        if not self.db_path.exists(): return []
        try:
            raw = json.loads(self.db_path.read_text(encoding="utf-8"))
            return [{"url": x["url"], "user": x["user"], "pass": _dpapi_unprotect(x["enc"])} for x in raw]
        except Exception:
            return []

    def _save(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [{"url": x["url"], "user": x["user"], "enc": _dpapi_protect(x["pass"])} for x in self.items]
        self.db_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def _refresh(self):
        self.table.setRowCount(len(self.items))
        for r, item in enumerate(self.items):
            self.table.setItem(r, 0, QTableWidgetItem(item["url"]))
            self.table.setItem(r, 1, QTableWidgetItem(item["user"]))
            self.table.setItem(r, 2, QTableWidgetItem("••••••••")) 

    def import_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите CSV-файл паролей", "", "CSV Files (*.csv)")
        if not path: return
        added = 0
        try:
            with open(path, encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    url = row.get("url") or row.get("URL") or row.get("name") or ""
                    user = row.get("username") or row.get("login") or row.get("Username") or ""
                    pwd = row.get("password") or row.get("Password") or ""
                    if url and pwd:
                        self.items.append({"url": url, "user": user, "pass": pwd})
                        added += 1
            self._save()
            self._refresh()
            QMessageBox.information(self, "Готово", f"Импортировано паролей: {added}")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", f"Не удалось прочитать CSV: {e}")

    def copy_selected(self):
        r = self.table.currentRow()
        if 0 <= r < len(self.items):
            QApplication.clipboard().setText(self.items[r]["pass"])
            QMessageBox.information(self, "Скопировано", "Пароль скопирован в буфер обмена!")

    def delete_selected(self):
        r = self.table.currentRow()
        if 0 <= r < len(self.items):
            self.items.pop(r)
            self._save()
            self._refresh()
