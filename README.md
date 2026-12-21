# Mexe-Boneco

Editor de animação 2D para Windows, inspirado no Draw Cartoons 2. Coloque bonecos, um gato articulado e objetos na cena,
arraste as articulações, marque quadros-chave e o programa anima o movimento entre eles.

## Recursos
- Boneco e gato articulados, mais bola, caixa, árvore, casa, sol, nuvem, estrela, coração e balão de fala
- **Construtor de personagem**: monte o seu por partes e articulações, com linhas, ovais, retângulos, círculos com rosto,
  imagens do seu computador e desenhos feitos no próprio programa. Dá para editar depois de salvo
- Quadros-chave com interpolação (linear, suave ou quique), pelo caminho mais curto entre os ângulos
- Ímã para encaixar objetos na grade e no chão, tamanho e giro de cada objeto
- Modelos prontos de movimento do boneco: andar, acenar e pular
- Salvar e abrir projetos (`.mexe`) e exportar vídeo **MP4**
- Os personagens que você cria ficam guardados em `%APPDATA%\MexeBoneco`

## Como usar (sem instalar nada além do Python)
1. Instale o Python em https://www.python.org/downloads/ e marque **Add python.exe to PATH**.
2. Dê dois cliques em `iniciar.bat`. Na primeira vez ele baixa as dependências (alguns minutos).

## Como gerar o .exe
- **Na nuvem (GitHub):** envie estes arquivos para um repositório. Em *Actions*, o fluxo "Gerar executável do Windows"
  roda sozinho a cada envio e cria o arquivo `MexeBoneco-Windows.zip` (aba *Artifacts*). Para publicar uma versão fixa,
  crie uma *tag* começando com `v` (por exemplo `v1.0`); o zip aparece em *Releases*.
- **No seu computador:** dê dois cliques em `gerar_exe.bat`. O programa fica em `dist\MexeBoneco\MexeBoneco.exe`.

O Windows pode mostrar "O Windows protegeu o seu computador" na primeira vez, porque o programa não é assinado.
Clique em *Mais informações* e depois em *Executar assim mesmo*.
