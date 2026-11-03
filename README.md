# Organizador de Supervisão de Provas

Aplicativo desktop para organizar a supervisão de professores durante semanas de provas.

---

## Requisitos para executar pelo Python

- Python 3.9 ou superior
- Nenhuma biblioteca externa é necessária (usa apenas `tkinter` e `sqlite3`, que já vêm com o Python)

> **Linux:** caso o `tkinter` não esteja instalado, execute:
> ```bash
> sudo apt install python3-tk
> ```

---

## Como executar

```bash
python main.py
```

O banco de dados (`organizador_salas.db`) será criado automaticamente na mesma pasta do arquivo `main.py`.

---

## Como usar

### Grade Semanal
- Use os botões **◀ Semana Anterior** e **Próxima Semana ▶** para navegar entre semanas.
- Clique em **Ir para semana...** para abrir um calendário e saltar para qualquer semana.
- Clique em qualquer célula da grade para ver ou agendar provas naquele dia e horário.
- Ao adicionar uma prova, informe a **disciplina**. O sistema atribui automaticamente uma **Banca**, um **Apoio** e um **Fiscal por sala**, seguindo as regras de prioridade descritas abaixo.
- Após a atribuição automática, você pode alterar qualquer função usando os menus suspensos dentro da célula de diálogo.

### Professores
- Cadastre professores informando **nome** e **disciplina**.
- Clique em **Nome** ou **Disciplina** no cabeçalho da lista para ordenar.
- Edite um professor com duplo clique ou pelo botão **Editar Selecionado**.
- Remova um professor: todas as provas em que ele estava alocado recebem um substituto automaticamente.
- Nomes duplicados não são permitidos.

### Salas
- Cadastre salas informando o **nome ou número**.
- Edite ou remova salas pela lista.
- Nomes duplicados não são permitidos.

### Matérias
- Lista de disciplinas disponíveis para vincular a professores e provas.
- Adicione, edite ou remova matérias conforme necessário.
- As matérias padrão são: Artes, Biologia, Física, Filosofia, Geografia, História, Inglês, Matemática, Português, Química, Redação e Sociologia.
- Nomes duplicados não são permitidos.

### Horários
- Gerencie os horários exibidos na grade semanal.
- Adicione horários no formato livre (ex: `13:00 – 14:40`).
- Use os botões **▲ Mover para Cima** e **▼ Mover para Baixo** para definir a ordem de exibição.
- Edite ou remova horários a qualquer momento.
- Nomes duplicados não são permitidos.

### Disponibilidade
- Selecione um professor no menu suspenso.
- Clique nas células da grade para alternar entre **Disponível** (verde) e **Indisponível** (vermelho) para cada horário da semana exibida.
- Ao marcar um professor como indisponível, o sistema remove automaticamente esse professor de qualquer prova já agendada naquele horário e atribui um substituto seguindo as mesmas regras de prioridade.

---

## Como gerar o executável (.exe) para Windows

1. Certifique-se de ter o Python instalado e disponível no PATH do sistema.
2. Execute o arquivo `build.bat` com um duplo clique (ou pelo Prompt de Comando).
3. Após a conclusão, o executável estará em `dist\OrganizadorDeProvas.exe`.
4. Copie o `.exe` para a pasta desejada — o banco de dados será criado automaticamente na mesma pasta ao executar pela primeira vez.

> **Nota:** Não é necessário instalar Python na máquina onde o `.exe` será usado.

---

## Estrutura do projeto

```
organizador-de-salas/
├── main.py        # Ponto de entrada da aplicação
├── db.py          # Operações com o banco de dados SQLite
├── scheduler.py   # Lógica de atribuição automática de supervisores
├── ui.py          # Interface gráfica (Tkinter)
├── build.bat      # Script para gerar o executável com PyInstaller
└── README.md      # Este arquivo
```

---

## Regras de atribuição automática

| Função  | Critério de escolha (em ordem de prioridade) |
|---------|----------------------------------------------|
| Banca   | 1º mesma disciplina da prova · 2º menos atribuições na semana · 3º sorteio aleatório |
| Apoio   | 1º mesma disciplina da prova · 2º menos atribuições na semana · 3º sorteio aleatório |
| Fiscal  | 1º menos atribuições na semana · 2º sorteio aleatório |

> **Atribuições na semana** = soma de todas as funções exercidas (Fiscal, Banca e Apoio).

Nenhum professor é alocado em dois papéis no mesmo horário.
Nenhum professor é fiscal da mesma sala em duas provas no mesmo dia.
