"""Documentos: páginas de PDF e capturas de página web viram quadros com nome de origem."""
import os
import shutil
import subprocess
import tempfile
import unittest

import imagem
import nucleo as N

PAGINA = '''<!doctype html><meta name="viewport" content="width=device-width">
<style>body{margin:0;font:20px sans-serif} h1{color:#036} section{height:1200px;border-bottom:4px solid #999}
@media (max-width:600px){h1{color:#c00}}</style>
<h1>Página de teste</h1><section>1</section><section>2</section>'''


class DocumentosTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        N.configurar(tipo='imagem', dados=self.tmp.name, url='http://127.0.0.1/', web='web', rotulo='Revisão',
                     cmd='revisao-imagem', obra='a peça', rodape='')

    def caminho(self, nome):
        return os.path.join(self.tmp.name, nome)

    def saida(self):
        return tempfile.mkdtemp(dir=self.tmp.name)

    @unittest.skipUnless(shutil.which('gs'), 'Ghostscript (gs) não instalado')
    def test_pdf_vira_uma_imagem_por_pagina(self):
        ps = self.caminho('doc.ps')
        with open(ps, 'w') as f:
            f.write('%!PS\n' + ''.join(f'/Helvetica findfont 40 scalefont setfont 72 700 moveto (Pagina {i}) show showpage\n' for i in (1, 2, 3)))
        pdf = self.caminho('relatorio.pdf')
        subprocess.run(['gs', '-q', '-dSAFER', '-dBATCH', '-dNOPAUSE', '-sDEVICE=pdfwrite', f'-sOutputFile={pdf}', ps], check=True)
        arqs, nomes = imagem.entradas([pdf], self.saida())
        self.assertEqual(nomes, ['relatorio.pdf · p. 1', 'relatorio.pdf · p. 2', 'relatorio.pdf · p. 3'])
        self.assertTrue(all(os.path.getsize(a) > 0 for a in arqs))

    def test_pdf_falso_da_erro_claro(self):
        falso = self.caminho('falso.pdf')
        with open(falso, 'w') as f:
            f.write('não é pdf')
        with self.assertRaises(N.Erro):
            imagem.entradas([falso], self.saida())

    @unittest.skipUnless(imagem.CHROME, 'Chrome ou Chromium não instalado')
    def test_pagina_web_em_computador_e_celular(self):
        html = self.caminho('site.html')
        with open(html, 'w') as f:
            f.write(PAGINA)
        arqs, nomes = imagem.entradas([html], self.saida(), larguras=(1440, 390))
        self.assertIn('site.html · computador', nomes)
        celular = [n for n in nomes if n.startswith('site.html · celular')]
        self.assertGreater(len(celular), 1)  # página comprida no celular é cortada em partes
        self.assertTrue(all(os.path.getsize(a) > 0 for a in arqs))
        self.assertEqual(len(arqs), len(nomes))


if __name__ == '__main__':
    unittest.main()
