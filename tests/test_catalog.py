"""Testes do catálogo. Rodar: python -m unittest discover tests"""
import unittest

from app import catalog


def emu(**extra):
    return {"emulators": [{"id": "e", "name": "E", "executable": "e.exe", "args": ["{rom}"], **extra}]}


BS = chr(92)   # uma barra invertida
HASH = "ab" * 32   # um SHA-256 válido (64 caracteres hexadecimais)


class SegurancaDoCatalogoTests(unittest.TestCase):
    def test_executable_so_pode_ser_relativo_a_pasta_do_emulador(self):
        for ok in ("mGBA.exe", "bin/emu.exe", BS.join(["bin", "emu.exe"]), "a.b/c.exe"):
            with self.subTest(ok=ok):
                self.assertEqual(catalog.parse(emu(executable=ok)).emulators[0].executable, ok)
        for ruim in (BS.join(["C:", "Windows", "System32", "cmd.exe"]), "C:/Windows/System32/cmd.exe",
                     BS * 2 + BS.join(["servidor", "pasta", "x.exe"]),
                     "/usr/bin/x", BS + "x.exe", "C:x.exe", BS.join(["..", "..", "evil.exe"]), "a/../../evil.exe",
                     "", None, 5):
            with self.subTest(ruim=ruim), self.assertRaises(catalog.CatalogError):
                catalog.parse(emu(executable=ruim))

    def test_sha256_opcional_e_validado(self):
        e = catalog.parse(emu(download={"file_id": "x", "sha256": HASH.upper()},
                              games=[{"id": "g", "title": "G", "rom": {"file_id": "y", "filename": "g.gba", "sha256": HASH}}]
                              )).emulators[0]
        self.assertEqual(e.download_sha256, HASH)           # guardado em minúsculas
        self.assertEqual(e.games[0].rom_sha256, HASH)
        sem = catalog.parse(emu(download={"file_id": "x"})).emulators[0]
        self.assertEqual(sem.download_sha256, "")           # sem hash = não confere (como antes)
        for ruim in ("abc", "z" * 64, HASH + "0", 123):
            with self.subTest(ruim=ruim), self.assertRaises(catalog.CatalogError):
                catalog.parse(emu(download={"file_id": "x", "sha256": ruim}))


class CatalogTests(unittest.TestCase):
    def test_window_mode_padrao_e_borderless(self):
        self.assertEqual(catalog.parse(emu()).emulators[0].window_mode, "default")
        self.assertEqual(catalog.parse(emu(window_mode="borderless")).emulators[0].window_mode, "borderless")

    def test_window_mode_invalido(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.parse(emu(window_mode="tela-cheia"))

    def test_id_de_jogo_repetido_entre_emuladores(self):
        game = {"id": "g", "title": "G", "rom": {"file_id": "x", "filename": "g.gba"}}
        raw = {"emulators": [
            {"id": "a", "name": "A", "executable": "a", "args": ["{rom}"], "games": [game]},
            {"id": "b", "name": "B", "executable": "b", "args": ["{rom}"], "games": [game]}]}
        with self.assertRaises(catalog.CatalogError):
            catalog.parse(raw)

    # ---------- controls (teclas do emulador) ----------

    def controls(self, **changes):
        base = {"file": "config.ini", "format": "ini", "section": "gba.input.QT_K", "key_encoding": "qt",
                "buttons": [{"id": "A", "label": "A", "group": "face", "key": "keyA", "default": "KeyK"},
                            {"id": "Up", "label": "Cima", "group": "dpad", "key": "keyUp", "default": "KeyW"}]}
        base.update(changes)
        return base

    def test_controls_valido(self):
        c = catalog.parse(emu(controls=self.controls())).emulators[0].controls
        self.assertEqual((c.file, c.format, c.section, c.key_encoding), ("config.ini", "ini", "gba.input.QT_K", "qt"))
        self.assertEqual([(b.id, b.label, b.group, b.key, b.default) for b in c.buttons],
                         [("A", "A", "face", "keyA", "KeyK"), ("Up", "Cima", "dpad", "keyUp", "KeyW")])

    def test_sem_controls_fica_none(self):
        self.assertIsNone(catalog.parse(emu()).emulators[0].controls)

    def test_controls_invalidos(self):
        botao = {"id": "A", "label": "A", "group": "face", "key": "keyA", "default": "KeyK"}
        casos = {
            "formato desconhecido": self.controls(format="yaml"),
            "encoding desconhecido": self.controls(key_encoding="sdl"),
            "tecla padrão fora da tabela": self.controls(buttons=[{**botao, "default": "NumpadEnter"}]),
            "id repetido": self.controls(buttons=[botao, botao]),
            "grupo desconhecido": self.controls(buttons=[{**botao, "group": "meio"}]),
            "arquivo absoluto": self.controls(file="C:/config.ini"),
            "arquivo saindo da pasta": self.controls(file="../config.ini"),
            "sem botões": self.controls(buttons=[]),
            "botão sem key": self.controls(buttons=[{k: v for k, v in botao.items() if k != "key"}]),
        }
        for nome, valor in casos.items():
            with self.subTest(nome), self.assertRaises(catalog.CatalogError):
                catalog.parse(emu(controls=valor))


if __name__ == "__main__":
    unittest.main()
