# Material comercial — TFD.Digital

Conteúdo comercial de apresentação do TFD.Digital para prefeituras,
produzido pela KS TEC. **Fora do escopo do projeto Django** — nenhum
arquivo aqui depende do Django, do banco de dados ou de qualquer
município real (o conteúdo é genérico, para venda, não para uma
instância já em produção).

## Arquivos

- **`index.html` / `style.css` / `script.js`** — página comercial
  estática, standalone (sem framework, sem build step). Abra
  `index.html` direto no navegador, ou sirva a pasta com qualquer
  servidor estático (`python -m http.server`, Nginx, GitHub Pages, etc.).
- **`assets/ks-tec-logo.png`** — logo da KS TEC usada na página e no PDF.
- **`gerar_pdf_institucional.py`** — script Python (usa só `reportlab`,
  já uma dependência do projeto principal) que gera o PDF A4 de
  apresentação comercial. Rodar com:
  ```
  python comercial/gerar_pdf_institucional.py
  ```
  Gera `TFD-Digital-Apresentacao-Comercial.pdf` nesta mesma pasta.

## Pendência antes de publicar/enviar

Os botões "Ver demonstração" (na página) e o texto correspondente (no
PDF) estão com o link **em branco de propósito** — procure por
`TODO (KS TEC)` em `index.html` e ajuste o `href="#"` para a URL real do
ambiente de demonstração antes de divulgar o material.

## Paleta e identidade

Azul (marca KS TEC, `#0016E1`), verde (saúde/produto, `#0F8A4B`) e
amarelo (destaque, `#E3A600`) — a mesma combinação pedida para a página
e para o PDF, usada com intenção: azul para confiança institucional,
verde para o domínio de saúde, amarelo só em pontos de destaque (nunca
como cor de fundo grande).
