"""Testes da atualização pelo GitHub (sem internet: o download é simulado)."""
import hashlib
import io
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from app import updates
from app.version import GITHUB_REPO

NAME = "Instalar-GerenciadorEmuladores-9.9.9.exe"
URL = f"https://github.com/{GITHUB_REPO}/releases/download/v9.9.9/{NAME}"


class FakeResponse(io.BytesIO):
    def __init__(self, data: bytes, final_url: str = "https://objects.githubusercontent.com/x", length: int | None = None):
        super().__init__(data)
        self._url = final_url
        self.headers = {} if length == 0 else {"Content-Length": str(len(data) if length is None else length)}

    def geturl(self):
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class UpdatesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        p = mock.patch.object(tempfile, "gettempdir", return_value=tmp)
        p.start()
        self.addCleanup(p.stop)
        self.tmp = Path(tmp)

    def download(self, data: bytes, sha: str | None = None, sha_text: str | None = None,
                 sha_error: Exception | None = None, sha_host: str = "https://objects.githubusercontent.com/s",
                 **fake):
        """Baixa com o GitHub simulado: o instalador e o arquivo .sha256 (que, por padrão, traz o hash certo)."""
        digest = hashlib.sha256(data).hexdigest() if sha is None else sha
        self.requested = []

        def fake_urlopen(req, timeout=None):
            self.requested.append(req.full_url)
            if req.full_url.endswith(".sha256"):
                if sha_error:
                    raise sha_error
                return FakeResponse((sha_text if sha_text is not None else f"{digest}  {NAME}" + chr(10)).encode(),
                                    final_url=sha_host)
            return FakeResponse(data, **fake)

        with mock.patch.object(updates.urllib.request, "urlopen", fake_urlopen):
            return updates.download_installer(URL, NAME)

    def test_compara_versoes(self):
        self.assertTrue(updates.is_newer("v1.10.0", "1.9.9"))
        self.assertFalse(updates.is_newer("1.1.3", "1.1.3"))

    def test_baixa_e_guarda_o_instalador(self):
        path = self.download(b"MZ" + b"x" * 100)
        self.assertEqual(path.name, NAME)
        self.assertEqual(path.read_bytes()[:2], b"MZ")
        self.assertEqual([p.name for p in path.parent.iterdir()], [NAME])   # sem sobra do .part

    def test_recusa_download_incompleto(self):
        with self.assertRaises(updates.UpdateError):
            self.download(b"MZ" + b"x" * 10, length=500)   # o GitHub prometeu 500 bytes e vieram 12
        self.assertEqual(list((self.tmp / "GerenciadorEmuladores-update").iterdir()), [])  # nada fica pela metade

    def test_recusa_arquivo_que_nao_e_exe(self):
        with self.assertRaises(updates.UpdateError):
            self.download(b"<html>erro</html>")

    def test_recusa_download_sem_tamanho_informado(self):
        with self.assertRaises(updates.UpdateError):
            self.download(b"MZ" + b"x" * 10, length=0)

    def test_recusa_endereco_fora_da_release(self):
        with self.assertRaises(updates.UpdateError):
            updates.download_installer("https://exemplo.com/" + NAME, NAME)
        with self.assertRaises(updates.UpdateError):
            updates.download_installer(URL, "malware.exe")

    def test_aceita_arquivo_sha256_so_com_o_hash(self):
        data = b"MZ" + b"x" * 50
        self.assertTrue(self.download(data, sha_text=hashlib.sha256(data).hexdigest().upper() + chr(10)).is_file())

    def test_recusa_instalador_com_hash_diferente(self):
        with self.assertRaises(updates.UpdateError):
            self.download(b"MZ" + b"x" * 50, sha="0" * 64)   # instalador trocado: o hash publicado não bate
        self.assertEqual(list((self.tmp / "GerenciadorEmuladores-update").iterdir()), [])   # nada fica no disco

    def test_recusa_release_sem_arquivo_sha256(self):
        err = urllib.error.HTTPError(URL + ".sha256", 404, "Not Found", {}, None)
        with self.assertRaises(updates.UpdateError):
            self.download(b"MZ" + b"x" * 50, sha_error=err)
        self.assertEqual(self.requested, [URL + ".sha256"])   # nem chegou a baixar o instalador

    def test_recusa_arquivo_sha256_invalido(self):
        for lixo in ("", "isto não é um hash", "abc123", "a" * 128):   # 128 = hash com o dobro do tamanho
            with self.subTest(lixo=lixo[:12]), self.assertRaises(updates.UpdateError):
                self.download(b"MZ" + b"x" * 50, sha_text=lixo)

    def test_recusa_arquivo_sha256_de_outro_dominio(self):
        with self.assertRaises(updates.UpdateError):
            self.download(b"MZ" + b"x" * 50, sha_host="https://site-estranho.com/a.sha256")

    def test_recusa_redirecionamento_para_outro_dominio(self):
        with self.assertRaises(updates.UpdateError):
            self.download(b"MZ" + b"x" * 10, final_url="https://site-estranho.com/a.exe")

    def check(self, final_url: str | None, local: str = "1.1.3"):
        """check() com o redirecionamento de /releases/latest simulado (sem internet)."""
        resp = FakeResponse(b"", final_url or "")
        with mock.patch.object(updates.urllib.request, "urlopen", return_value=resp),                 mock.patch.object(updates, "is_newer", lambda r: updates._as_tuple(r) > updates._as_tuple(local)):
            return updates.check()

    def test_check_acha_versao_nova_pelo_redirecionamento(self):
        info = self.check(f"https://github.com/{GITHUB_REPO}/releases/tag/v1.1.4")
        self.assertTrue(info["available"])
        self.assertEqual(info["version"], "1.1.4")
        self.assertEqual(info["asset_url"], f"{updates._RELEASE_PREFIX}v1.1.4/Instalar-GerenciadorEmuladores-1.1.4.exe")
        self.assertEqual(info["asset_name"], "Instalar-GerenciadorEmuladores-1.1.4.exe")

    def test_check_sem_novidade_ou_sem_release(self):
        self.assertFalse(self.check(f"https://github.com/{GITHUB_REPO}/releases/tag/v1.1.3")["available"])   # mesma versão
        self.assertFalse(self.check(f"https://github.com/{GITHUB_REPO}/releases")["available"])             # sem release ainda
        self.assertFalse(self.check("https://site-estranho.com/releases/tag/v9.9.9")["available"])          # outro endereço
        with mock.patch.object(updates.urllib.request, "urlopen", side_effect=OSError("sem internet")):
            self.assertFalse(updates.check()["available"])


if __name__ == "__main__":
    unittest.main()
