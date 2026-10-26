# Histórico de versões

## 0.2.7
- Nova janela **Ferramentas → Extrair BIOS de arquivo .CAP**: abre o .CAP, mostra o cabeçalho, o tamanho e se a imagem parece uma BIOS (descritor Intel, placa AMD, volumes UEFI), e salva a BIOS limpa como arquivo novo ou abre no buffer.
- O tamanho da BIOS é sempre detectado automaticamente pelo cabeçalho; o início pode ser ajustado manualmente e o resultado é recalculado na hora.

## 0.2.6
- Corrige a remoção do cabeçalho .CAP: agora lê a posição da imagem nas cápsulas AMI (ASUS), aceita cápsulas assinadas (com assinatura no fim) e BIOS de placas AMD, e funciona mesmo sem memória selecionada.
- Quando não é possível remover o cabeçalho, o programa explica o motivo (tamanho do chip diferente, arquivo menor que o chip etc.).
- Removida a gravação turbo, que não funcionava de forma confiável. O benchmark agora mede leitura e gravação.

## 0.2.5
- Corrige a atualização do banco de chips a partir do flashrom, que mudou o formato dos arquivos em 22/10/2026 (tamanhos e tensões agora como apelidos `SIZE_8MiB`, `MV_3600`). O conversor passou a entender esses apelidos de forma genérica.

## 0.2.4
- Corrige a atualização do banco de chips em algumas distros Linux (erro de certificado SSL): os certificados agora vão embutidos no programa, com a verificação de segurança sempre ligada.
- Mensagem clara quando nenhuma fonte do banco de chips pôde ser baixada.
- Gravação sem mudanças agora avisa "nada para gravar: o chip já tinha esse conteúdo".

## 0.2.3
- Linux agora é distribuído como **AppImage** (um arquivo único, sem instalar).
- Na primeira abertura do AppImage, o programa oferece criar o atalho na área de trabalho e no menu e instalar a regra USB do CH341A; o atalho se corrige sozinho se o arquivo mudar de pasta.
- Novos itens no menu Ferramentas (Linux): atalho e regra USB.

## 0.2.2
- Instaladores: Windows (Inno Setup) e Linux (`instalar.sh`), com atalho na área de trabalho e no menu.
- Ícone do programa.
- Correção do layout do painel lateral (barra de rolagem por cima dos quadros).
- Menu fixo no topo (Arquivo / Ferramentas / Ajuda).

## 0.2.1
- Aviso de conclusão no centro da tela (liga/desliga).
- Pesquisa de texto no buffer, com lista de ocorrências (ASCII e UTF-16).

## 0.2.0
- Leitura dupla e análise contra mau contato; teste do clipe.
- Regiões Intel (gravar só a BIOS), remoção de cabeçalho .CAP, transplante de dados da placa.
- Gravação turbo (libusb) e benchmark.
- Identificação do conteúdo do dump, editor de EDID, comparação visual.
- Histórico de serviços, backup antes de gravar, interface em inglês, versão portátil.

## 0.1.x
- Primeira versão: SPI 25xx e EEPROM I²C 24xx, drivers libusb e CH341DLL, gravação inteligente,
  editor hexadecimal, banco de chips com atualização automática (flashrom, IMSProg, AsProgrammer).
