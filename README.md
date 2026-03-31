# 🌿 EcoCampina

**Aplicativo de denúncias de descarte irregular de lixo em Campina Grande, PB.**

---

## 📁 Estrutura do Projeto

```
ecocampina/
├── app.py                  ← Backend Flask (Python)
├── requirements.txt        ← Dependências Python
├── ecocampina.db           ← Banco de dados SQLite (criado automaticamente)
├── templates/
│   └── index.html          ← Página HTML com Jinja2
└── static/
    ├── css/
    │   └── style.css       ← Estilos visuais
    ├── js/
    │   └── main.js         ← JavaScript (upload, mapa, etc.)
    └── uploads/            ← Fotos enviadas pelos usuários
```

---

## 🚀 Como Rodar

### 1. Instale o Python (se não tiver)
Baixe em: https://www.python.org/downloads/

### 2. Instale as dependências
Abra o terminal na pasta do projeto e rode:
```bash
pip install -r requirements.txt
```

### 3. Rode o servidor
```bash
python app.py
```

### 4. Acesse no navegador
```
http://localhost:5000
```

### Mapa (sem Google, sem chave)
O mapa usa **[Leaflet](https://leafletjs.com/)** + **[OpenStreetMap](https://www.openstreetmap.org/)** (blocos de mapa gratuitos). A busca de endereço passa pelo Flask (**`/api/geocode/*`**) e consulta o **[Nominatim](https://nominatim.org/)** (OpenStreetMap), com **User-Agent** adequado.  
Use com moderação em projetos públicos (o Nominatim tem política de uso; para produção pesada há que hospedar instância própria ou outro provedor).

---

## ⚙️ Tecnologias Usadas

| Camada    | Tecnologia              |
|-----------|-------------------------|
| Backend   | Python + Flask          |
| Banco     | SQLite (via Python)     |
| Frontend  | HTML + CSS + JavaScript |
| Templates | Jinja2 (Flask)          |
| Mapa      | Leaflet + OpenStreetMap |

---

## 🗺️ Funcionalidades

- [x] Formulário de denúncia (título, categoria, descrição, localização)
- [x] Upload de foto com preview
- [x] Banco de dados SQLite persistente
- [x] Lista de denúncias com filtros (Todas / Pendentes / Resolvidas)
- [x] Atualização de status diretamente na lista
- [x] Remoção de denúncias
- [x] Estatísticas em tempo real
- [x] Mapa interativo com Leaflet + OpenStreetMap (geocodificação via Nominatim no backend)
- [ ] Sistema de login (próxima etapa)
- [ ] Painel administrativo (próxima etapa)

---

## 👥 Equipe EcoCampina

Desenvolvido como projeto acadêmico para Campina Grande, PB.  
Juntos por uma cidade mais limpa! 💚
