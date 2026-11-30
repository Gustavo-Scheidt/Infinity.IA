# Segurança — INFINITY AI

Requisitos que devem ser implementados antes de aceitar projetos de terceiros:

- Validar tamanho do ZIP, quantidade de arquivos e tamanho total extraído.
- Impedir Zip Slip e outros caminhos de extração maliciosos.
- Excluir `.env`, chaves, credenciais e arquivos secretos do contexto enviado à IA.
- Nunca executar código enviado pelo usuário no processo principal da API; os testes Python agora rodam apenas em container Docker restrito.
- O container usa `--pull=never`, `--network=none`, filesystem somente leitura, capabilities removidas, `no-new-privileges`, UID 65534, limites de PIDs/memória/CPU e timeout. O projeto corrigido é montado como somente leitura.
- A imagem padrão precisa ser criada localmente com `docker build -t infinity-validator:python311-pytest -f backend/validator/Dockerfile backend/validator`. Dependências extras do projeto têm que estar pré-instaladas em uma imagem customizada revisada; o container não tem acesso à rede.
- Sem Docker, imagem, testes Python detectáveis ou linguagem com executor, o resultado fica bloqueado e o ZIP não pode ser exportado. O Docker daemon é uma dependência privilegiada: restrinja o acesso ao socket e rode a API com privilégio mínimo.
- Validar hash/conteúdo original antes de aplicar qualquer patch.
- Marcar sugestões como desatualizadas quando o arquivo de origem mudar.
- Manter a chave da API de IA somente no backend.
