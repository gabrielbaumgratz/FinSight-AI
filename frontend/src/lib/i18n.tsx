import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'

// i18n mínimo: o texto em inglês é a chave; cada entrada traz [português, espanhol].
export type Lang = 'en' | 'pt' | 'es'
export const LANGS: { value: Lang; label: string; full: string }[] = [
  { value: 'en', label: 'EN', full: 'English' },
  { value: 'pt', label: 'PT', full: 'Português' },
  { value: 'es', label: 'ES', full: 'Español' },
]
const KEY = 'finsight.lang'

const T: Record<string, [string, string]> = {
  // Shell e navegação
  Overview: ['Visão geral', 'Resumen'],
  Documents: ['Documentos', 'Documentos'],
  Research: ['Pesquisa', 'Investigación'],
  Compare: ['Comparar', 'Comparar'],
  Evaluation: ['Avaliação', 'Evaluación'],
  Settings: ['Configurações', 'Configuración'],
  Main: ['Principal', 'Principal'],
  Organization: ['Organização', 'Organización'],
  Organizations: ['Organizações', 'Organizaciones'],
  'New organization': ['Nova organização', 'Nueva organización'],
  'Create organization': ['Criar organização', 'Crear organización'],
  'Organization name': ['Nome da organização', 'Nombre de la organización'],
  'Each organization is a separate workspace, for example one per company or client. Documents are never shared between them.':
    [
      'Cada organização é um workspace separado, por exemplo um por empresa ou cliente. Os documentos nunca são compartilhados entre elas.',
      'Cada organización es un espacio de trabajo separado, por ejemplo uno por empresa o cliente. Los documentos nunca se comparten entre ellas.',
    ],
  'e.g. Acme Capital research': ['ex.: Research da Acme Capital', 'p. ej.: Research de Acme Capital'],
  'Creating…': ['Criando…', 'Creando…'],
  'Sign out': ['Sair', 'Cerrar sesión'],
  Theme: ['Tema', 'Tema'],
  Light: ['Claro', 'Claro'],
  Dark: ['Escuro', 'Oscuro'],
  System: ['Sistema', 'Sistema'],
  'Switch to light theme': ['Mudar para o tema claro', 'Cambiar al tema claro'],
  'Switch to dark theme': ['Mudar para o tema escuro', 'Cambiar al tema oscuro'],
  Language: ['Idioma', 'Idioma'],
  'Open menu': ['Abrir menu', 'Abrir menú'],
  'Close menu': ['Fechar menu', 'Cerrar menú'],
  Menu: ['Menu', 'Menú'],
  'Account menu': ['Menu da conta', 'Menú de la cuenta'],
  'Guided tour': ['Tour guiado', 'Tour guiado'],
  'Take the guided tour': ['Fazer o tour guiado', 'Hacer el tour guiado'],
  Close: ['Fechar', 'Cerrar'],
  Cancel: ['Cancelar', 'Cancelar'],
  Done: ['Pronto', 'Listo'],
  // Login
  'Sign in to your research workspace': ['Entre no seu workspace de pesquisa', 'Entra a tu espacio de investigación'],
  'Create your workspace': ['Crie seu workspace', 'Crea tu espacio de trabajo'],
  'Answers from your own financial reports, each linked to the page it came from.': [
    'Respostas dos seus próprios relatórios financeiros, cada uma ligada à página de onde veio.',
    'Respuestas de tus propios informes financieros, cada una vinculada a la página de donde salió.',
  ],
  'Full name': ['Nome completo', 'Nombre completo'],
  '(optional)': ['(opcional)', '(opcional)'],
  'e.g. Equity research team': ['ex.: Time de research', 'p. ej.: Equipo de research'],
  'Optional. Leave it empty and we create a personal workspace for you. You can invite others later.': [
    'Opcional. Se deixar em branco, criamos um workspace pessoal para você. Dá para convidar outras pessoas depois.',
    'Opcional. Si lo dejas vacío, creamos un espacio personal para ti. Puedes invitar a otras personas después.',
  ],
  Email: ['E-mail', 'Correo electrónico'],
  Password: ['Senha', 'Contraseña'],
  'At least 10 characters, mixing letters with digits or symbols.': [
    'Pelo menos 10 caracteres, misturando letras com números ou símbolos.',
    'Al menos 10 caracteres, combinando letras con números o símbolos.',
  ],
  'Please wait…': ['Aguarde…', 'Espera…'],
  'Sign in': ['Entrar', 'Entrar'],
  'Create account': ['Criar conta', 'Crear cuenta'],
  'New here? Create an account': ['Primeira vez aqui? Crie uma conta', '¿Primera vez? Crea una cuenta'],
  'Already have an account? Sign in': ['Já tem conta? Entre', '¿Ya tienes cuenta? Entra'],
  'Example of a finished answer': ['Exemplo de resposta pronta', 'Ejemplo de respuesta terminada'],
  'Every answer shows where it came from. The orange S1 tag is a citation: it opens the exact page and excerpt of your document.':
    [
      'Toda resposta mostra de onde veio. A etiqueta laranja S1 é uma citação: ela abre a página e o trecho exato do seu documento.',
      'Cada respuesta muestra de dónde viene. La etiqueta naranja S1 es una cita: abre la página y el fragmento exacto de tu documento.',
    ],
  'Example from the synthetic evaluation corpus (fictional company).': [
    'Exemplo do corpus sintético de avaliação (empresa fictícia).',
    'Ejemplo del corpus sintético de evaluación (empresa ficticia).',
  ],
  'Could not sign in': ['Não foi possível entrar', 'No se pudo entrar'],
  // Overview
  'Upload report': ['Enviar relatório', 'Subir informe'],
  'Ask a question': ['Fazer uma pergunta', 'Hacer una pregunta'],
  'Being indexed': ['Em indexação', 'En indexación'],
  Indexed: ['Indexado', 'Indexado'],
  Failed: ['Falhou', 'Falló'],
  'Recent documents': ['Documentos recentes', 'Documentos recientes'],
  'View all': ['Ver todos', 'Ver todos'],
  Document: ['Documento', 'Documento'],
  Company: ['Empresa', 'Empresa'],
  Year: ['Ano', 'Año'],
  Status: ['Situação', 'Estado'],
  'Recent research': ['Pesquisas recentes', 'Investigaciones recientes'],
  'Open workspace': ['Abrir workspace', 'Abrir espacio'],
  'No questions asked yet.': ['Nenhuma pergunta feita ainda.', 'Aún no se ha hecho ninguna pregunta.'],
  Activity: ['Atividade', 'Actividad'],
  'Nothing has happened in this workspace yet.': ['Nada aconteceu neste workspace ainda.', 'Aún no ha pasado nada en este espacio.'],
  'Reports you upload appear here with their indexing status.': [
    'Os relatórios enviados aparecem aqui com a situação da indexação.',
    'Los informes que subas aparecerán aquí con su estado de indexación.',
  ],
  'No documents yet. Upload an annual or quarterly report to start.': [
    'Nenhum documento ainda. Envie um relatório anual ou trimestral para começar.',
    'Aún no hay documentos. Sube un informe anual o trimestral para empezar.',
  ],
  'Get started in three steps': ['Comece em três passos', 'Empieza en tres pasos'],
  'Upload a report': ['Envie um relatório', 'Sube un informe'],
  'Any annual or quarterly report works (PDF, Word or text).': [
    'Qualquer relatório anual ou trimestral serve (PDF, Word ou texto).',
    'Sirve cualquier informe anual o trimestral (PDF, Word o texto).',
  ],
  'Ask your first question': ['Faça sua primeira pergunta', 'Haz tu primera pregunta'],
  'Try: Why did revenue change this year?': [
    'Experimente: Por que a receita mudou neste ano?',
    'Prueba: ¿Por qué cambió el ingreso este año?',
  ],
  'See how it works': ['Veja como funciona', 'Mira cómo funciona'],
  'A one-minute tour of every screen.': ['Um tour de um minuto por todas as telas.', 'Un tour de un minuto por todas las pantallas.'],
  Start: ['Começar', 'Empezar'],
  '{done} of {total} done': ['{done} de {total} concluídos', '{done} de {total} completados'],
  'Hide this guide': ['Ocultar este guia', 'Ocultar esta guía'],
  // Documentos
  'Search title or company': ['Buscar por título ou empresa', 'Buscar por título o empresa'],
  'Search documents': ['Buscar documentos', 'Buscar documentos'],
  'All companies': ['Todas as empresas', 'Todas las empresas'],
  'All types': ['Todos os tipos', 'Todos los tipos'],
  'All years': ['Todos os anos', 'Todos los años'],
  'Any status': ['Qualquer situação', 'Cualquier estado'],
  Processing: ['Processando', 'Procesando'],
  Queued: ['Na fila', 'En cola'],
  Type: ['Tipo', 'Tipo'],
  Period: ['Período', 'Período'],
  Pages: ['Páginas', 'Páginas'],
  Chunks: ['Trechos', 'Fragmentos'],
  Added: ['Adicionado', 'Añadido'],
  'Upload a financial report': ['Enviar um relatório financeiro', 'Subir un informe financiero'],
  'Drop a file here or choose one': ['Solte um arquivo aqui ou escolha um', 'Suelta un archivo aquí o elige uno'],
  'PDF, DOCX or TXT, up to 50 MB': ['PDF, DOCX ou TXT, até 50 MB', 'PDF, DOCX o TXT, hasta 50 MB'],
  'Leave fields empty to let FinSight detect them from the document. Values you enter always win.': [
    'Deixe os campos vazios para o FinSight detectar pelo documento. O que você preencher sempre vale mais.',
    'Deja los campos vacíos para que FinSight los detecte del documento. Lo que escribas siempre prevalece.',
  ],
  Title: ['Título', 'Título'],
  Detect: ['Detectar', 'Detectar'],
  'Fiscal year': ['Ano fiscal', 'Año fiscal'],
  'Upload and index': ['Enviar e indexar', 'Subir e indexar'],
  'Uploading…': ['Enviando…', 'Subiendo…'],
  'No documents match these filters.': ['Nenhum documento corresponde a esses filtros.', 'Ningún documento coincide con estos filtros.'],
  'No reports yet. Annual reports, quarterly filings and earnings decks all work.': [
    'Nenhum relatório ainda. Relatórios anuais, trimestrais e apresentações de resultados funcionam.',
    'Aún no hay informes. Sirven informes anuales, trimestrales y presentaciones de resultados.',
  ],
  'Choose a PDF, DOCX or TXT file.': ['Escolha um arquivo PDF, DOCX ou TXT.', 'Elige un archivo PDF, DOCX o TXT.'],
  'This exact file is already in the library.': ['Este mesmo arquivo já está na biblioteca.', 'Este mismo archivo ya está en la biblioteca.'],
  // Pesquisa
  Conversations: ['Conversas', 'Conversaciones'],
  'New question': ['Nova pergunta', 'Nueva pregunta'],
  'No conversations yet.': ['Nenhuma conversa ainda.', 'Aún no hay conversaciones.'],
  'Ask your reports': ['Pergunte aos seus relatórios', 'Pregunta a tus informes'],
  'Every answer cites the page it came from, or says the documents do not cover it.': [
    'Toda resposta cita a página de onde veio, ou diz que os documentos não cobrem o assunto.',
    'Cada respuesta cita la página de donde viene, o dice que los documentos no cubren el tema.',
  ],
  'Upload and index a report to start asking questions.': [
    'Envie e indexe um relatório para começar a perguntar.',
    'Sube e indexa un informe para empezar a preguntar.',
  ],
  'Answers cite only documents in scope. Earlier answers are never used as evidence.': [
    'As respostas citam só os documentos do escopo. Respostas anteriores nunca são usadas como evidência.',
    'Las respuestas citan solo los documentos del alcance. Las respuestas anteriores nunca se usan como evidencia.',
  ],
  'All indexed documents': ['Todos os documentos indexados', 'Todos los documentos indexados'],
  'Ask about revenue drivers, debt, risks, changes between periods…': [
    'Pergunte sobre receita, dívida, riscos, mudanças entre períodos…',
    'Pregunta sobre ingresos, deuda, riesgos, cambios entre períodos…',
  ],
  Question: ['Pergunta', 'Pregunta'],
  'Send question': ['Enviar pergunta', 'Enviar pregunta'],
  Stop: ['Parar', 'Detener'],
  Evidence: ['Evidência', 'Evidencia'],
  'Sources cited by the selected answer appear here, with the page and the exact excerpt.': [
    'As fontes citadas pela resposta selecionada aparecem aqui, com a página e o trecho exato.',
    'Las fuentes citadas por la respuesta seleccionada aparecen aquí, con la página y el fragmento exacto.',
  ],
  'Open page': ['Abrir página', 'Abrir página'],
  'Show retrieval trace': ['Ver trilha da busca', 'Ver rastro de la búsqueda'],
  'Hide retrieval trace': ['Ocultar trilha da busca', 'Ocultar rastro de la búsqueda'],
  'Mock provider': ['Provedor simulado', 'Proveedor simulado'],
  'Writing… citations are checked when the answer completes': [
    'Escrevendo… as citações são conferidas quando a resposta termina',
    'Escribiendo… las citas se verifican al terminar la respuesta',
  ],
  Grounded: ['Ancorada', 'Fundamentada'],
  'Partly verified': ['Parcialmente verificada', 'Parcialmente verificada'],
  'Not in documents': ['Não está nos documentos', 'No está en los documentos'],
  Unverified: ['Não verificada', 'Sin verificar'],
  'Figure not matched': ['Número não encontrado', 'Cifra no encontrada'],
  // Atividade
  'Uploaded a document': ['Enviou um documento', 'Subió un documento'],
  'Reprocessed a document': ['Reprocessou um documento', 'Reprocesó un documento'],
  'Deleted a document': ['Excluiu um documento', 'Eliminó un documento'],
  'Edited document details': ['Editou os dados de um documento', 'Editó los datos de un documento'],
  'Opened an original file': ['Abriu um arquivo original', 'Abrió un archivo original'],
  'Uploaded a new version': ['Enviou uma nova versão', 'Subió una nueva versión'],
  'Reviewed an extracted figure': ['Revisou um número extraído', 'Revisó una cifra extraída'],
  'Changed AI settings': ['Alterou as configurações de IA', 'Cambió la configuración de IA'],
  'Added a member': ['Adicionou um membro', 'Añadió un miembro'],
  'Signed in': ['Entrou na conta', 'Inició sesión'],
  'Created the workspace': ['Criou o workspace', 'Creó el espacio de trabajo'],
  'Created an organization': ['Criou uma organização', 'Creó una organización'],
  // Settings
  'Changes apply to everyone in this organization.': [
    'As mudanças valem para todas as pessoas desta organização.',
    'Los cambios se aplican a todas las personas de esta organización.',
  ],
  'Only admins can change AI settings for this organization.': [
    'Só administradores podem alterar as configurações de IA desta organização.',
    'Solo los administradores pueden cambiar la configuración de IA de esta organización.',
  ],
  'Save changes': ['Salvar alterações', 'Guardar cambios'],
  'Saving…': ['Salvando…', 'Guardando…'],
  Saved: ['Salvo', 'Guardado'],
  'Language model': ['Modelo de linguagem', 'Modelo de lenguaje'],
  'Writes the answers from the retrieved passages. API keys are saved encrypted on the server and never shown without your password.': [
    'Escreve as respostas a partir dos trechos recuperados. As chaves de API ficam salvas cifradas no servidor e só aparecem com a sua senha.',
    'Redacta las respuestas a partir de los fragmentos recuperados. Las claves de API se guardan cifradas en el servidor y solo se muestran con tu contraseña.',
  ],
  Provider: ['Provedor', 'Proveedor'],
  Model: ['Modelo', 'Modelo'],
  'Type or pick a model name': ['Digite ou escolha o nome de um modelo', 'Escribe o elige el nombre de un modelo'],
  Connected: ['Conectado', 'Conectado'],
  'Not connected': ['Não conectado', 'No conectado'],
  'To connect it, add these to the server settings (.env) and restart the API:': [
    'Para conectar, adicione isto nas configurações do servidor (.env) e reinicie a API:',
    'Para conectarlo, añade esto a la configuración del servidor (.env) y reinicia la API:',
  ],
  'Connect another provider': ['Conectar outro provedor', 'Conectar otro proveedor'],
  'Gemini, Claude, GPT, a local Ollama model, or any OpenAI-compatible service (DeepSeek, Groq, OpenRouter, Mistral…). Pick one to see what it needs.': [
    'Gemini, Claude, GPT, um modelo local no Ollama ou qualquer serviço compatível com OpenAI (DeepSeek, Groq, OpenRouter, Mistral…). Escolha um para ver o que ele precisa.',
    'Gemini, Claude, GPT, un modelo local en Ollama o cualquier servicio compatible con OpenAI (DeepSeek, Groq, OpenRouter, Mistral…). Elige uno para ver qué necesita.',
  ],
  'Mock: answers are extracted sentences, not generated text': [
    'Simulado: as respostas são frases extraídas, não texto gerado',
    'Simulado: las respuestas son frases extraídas, no texto generado',
  ],
  'No key on the server: questions will fail until one is set': [
    'Sem chave no servidor: as perguntas vão falhar até uma ser configurada',
    'Sin clave en el servidor: las preguntas fallarán hasta configurar una',
  ],
  Embeddings: ['Embeddings', 'Embeddings'],
  'Turns passages and questions into vectors. Each vector records the model that made it, so models are never mixed.': [
    'Transforma trechos e perguntas em vetores. Cada vetor guarda o modelo que o gerou, então modelos nunca se misturam.',
    'Convierte fragmentos y preguntas en vectores. Cada vector guarda el modelo que lo generó, así que los modelos nunca se mezclan.',
  ],
  'Existing documents keep their current vectors. Reprocess them to search with the new model; until then, search falls back to full-text.': [
    'Os documentos existentes mantêm os vetores atuais. Reprocesse-os para buscar com o novo modelo; até lá, a busca usa só texto.',
    'Los documentos existentes conservan sus vectores actuales. Reprocésalos para buscar con el nuevo modelo; hasta entonces, la búsqueda usa solo texto.',
  ],
  Retrieval: ['Busca', 'Búsqueda'],
  'How candidates are found, fused and reranked before the model sees them.': [
    'Como os candidatos são encontrados, combinados e reordenados antes de o modelo vê-los.',
    'Cómo se encuentran, combinan y reordenan los candidatos antes de que el modelo los vea.',
  ],
  Reranker: ['Reordenação', 'Reordenación'],
  Fusion: ['Combinação', 'Combinación'],
  'Sources per answer': ['Fontes por resposta', 'Fuentes por respuesta'],
  'Vector search': ['Busca vetorial', 'Búsqueda vectorial'],
  'Full-text search': ['Busca por texto', 'Búsqueda por texto'],
  'Query expansion with financial synonyms': ['Expansão da pergunta com sinônimos financeiros', 'Expansión de la pregunta con sinónimos financieros'],
  'Multi-query retrieval (needs a language model)': ['Busca com várias perguntas (precisa de um modelo)', 'Búsqueda con varias preguntas (necesita un modelo)'],
  'Expand to the surrounding section': ['Expandir para a seção ao redor', 'Expandir a la sección circundante'],
  Appearance: ['Aparência', 'Apariencia'],
  'Theme and language are saved in this browser.': ['Tema e idioma ficam salvos neste navegador.', 'El tema y el idioma se guardan en este navegador.'],
  // Comparar, Avaliação e Detalhe do documento
  'Compare reports': ['Comparar relatórios', 'Comparar informes'],
  'Pick two or more indexed reports. Figures are extracted from tables and computed in Python; nothing here is generated by a language model.': ['Escolha dois ou mais relatórios indexados. Os valores vêm das tabelas e são calculados em Python; nada aqui é gerado por um modelo de linguagem.', 'Elige dos o más informes indexados. Las cifras salen de las tablas y se calculan en Python; nada aquí lo genera un modelo de lenguaje.'],
  'Reports': ['Relatórios', 'Informes'],
  '{n} selected': ['{n} selecionados', '{n} seleccionados'],
  'No indexed reports yet.': ['Nenhum relatório indexado ainda.', 'Aún no hay informes indexados.'],
  'Comparing…': ['Comparando…', 'Comparando…'],
  'The comparison table appears here, with the source page of every figure.': ['A tabela de comparação aparece aqui, com a página de origem de cada valor.', 'La tabla de comparación aparece aquí, con la página de origen de cada cifra.'],
  'Metric for chart': ['Métrica do gráfico', 'Métrica del gráfico'],
  'The latest selected report is shown in green. Bars in different currencies are not comparable.': ['O relatório selecionado mais recente aparece em verde. Barras em moedas diferentes não são comparáveis.', 'El informe seleccionado más reciente aparece en verde. Las barras en monedas distintas no son comparables.'],
  'Extracted figures': ['Valores extraídos', 'Cifras extraídas'],
  'Metric': ['Métrica', 'Métrica'],
  'Change': ['Variação', 'Variación'],
  'Revenue': ['Receita', 'Ingresos'],
  'Operating income': ['Resultado operacional', 'Resultado operativo'],
  'Net income': ['Lucro líquido', 'Utilidad neta'],
  'EBITDA': ['EBITDA', 'EBITDA'],
  'Total assets': ['Ativo total', 'Activos totales'],
  'Total liabilities': ['Passivo total', 'Pasivos totales'],
  'Total debt': ['Dívida total', 'Deuda total'],
  'Operating cash flow': ['Fluxo de caixa operacional', 'Flujo de caja operativo'],
  'Operating expenses': ['Despesas operacionais', 'Gastos operativos'],
  'Gross profit': ['Lucro bruto', 'Utilidad bruta'],
  'Annual report': ['Relatório anual', 'Informe anual'],
  'Quarterly report': ['Relatório trimestral', 'Informe trimestral'],
  'Financial statement': ['Demonstração financeira', 'Estado financiero'],
  'Earnings presentation': ['Apresentação de resultados', 'Presentación de resultados'],
  'Management report': ['Relatório da administração', 'Informe de gestión'],
  'Disclosure': ['Fato relevante', 'Hecho relevante'],
  'Other': ['Outro', 'Otro'],
  'Measured retrieval and answer quality on the curated question set.': ['Qualidade medida da busca e das respostas no conjunto de perguntas curado.', 'Calidad medida de la búsqueda y de las respuestas en el conjunto de preguntas curado.'],
  'Evaluation run': ['Execução da avaliação', 'Ejecución de la evaluación'],
  'No evaluation has run yet. Run': ['Nenhuma avaliação foi executada ainda. Rode', 'Aún no se ha ejecutado ninguna evaluación. Ejecuta'],
  'in the backend, or start one from the API.': ['no backend, ou inicie uma pela API.', 'en el backend, o inicia una desde la API.'],
  'Mean reciprocal rank by configuration': ['Mean reciprocal rank por configuração', 'Mean reciprocal rank por configuración'],
  'Higher is better': ['Quanto maior, melhor', 'Cuanto mayor, mejor'],
  'Answer quality': ['Qualidade das respostas', 'Calidad de las respuestas'],
  'not run': ['não executado', 'no ejecutado'],
  'Answers came from the extractive mock, so these numbers measure the pipeline, not a language model.': ['As respostas vieram do provedor simulado, então esses números medem o pipeline, não um modelo de linguagem.', 'Las respuestas vinieron del proveedor simulado, así que estos números miden el pipeline, no un modelo de lenguaje.'],
  'Faithfulness': ['Fidelidade', 'Fidelidad'],
  'Citation correctness': ['Correção das citações', 'Corrección de las citas'],
  'Context relevance': ['Relevância do contexto', 'Relevancia del contexto'],
  'Answer relevance': ['Relevância da resposta', 'Relevancia de la respuesta'],
  'Abstains when the answer is absent': ['Se abstém quando a resposta não existe', 'Se abstiene cuando la respuesta no existe'],
  'Abstains when the answer exists': ['Se abstém quando a resposta existe', 'Se abstiene cuando la respuesta existe'],
  'Fabricated citations removed': ['Citações inventadas removidas', 'Citas inventadas eliminadas'],
  'Generation was not evaluated in this run.': ['A geração não foi avaliada nesta execução.', 'La generación no se evaluó en esta ejecución.'],
  'Retrieval metrics': ['Métricas de busca', 'Métricas de búsqueda'],
  'Answerable questions only': ['Só perguntas com resposta', 'Solo preguntas con respuesta'],
  'Configuration': ['Configuração', 'Configuración'],
  'Latency ms': ['Latência (ms)', 'Latencia (ms)'],
  'Per question': ['Por pergunta', 'Por pregunta'],
  'Expected': ['Esperado', 'Esperado'],
  'Outcome': ['Resultado', 'Resultado'],
  'Citations correct': ['Citações corretas', 'Citas correctas'],
  'Answer': ['Responder', 'Responder'],
  'Abstain': ['Abster-se', 'Abstenerse'],
  'Abstained': ['Absteve-se', 'Se abstuvo'],
  'Vector only': ['Só vetorial', 'Solo vectorial'],
  'Full-text only': ['Só texto completo', 'Solo texto completo'],
  'Hybrid, RRF order': ['Híbrida, ordem da RRF', 'Híbrida, orden de RRF'],
  'Hybrid + heuristic rerank': ['Híbrida + reordenação heurística', 'Híbrida + reordenación heurística'],
  'Hybrid + cross-encoder': ['Híbrida + cross-encoder', 'Híbrida + cross-encoder'],
  'Weighted fusion + cross-encoder': ['Fusão ponderada + cross-encoder', 'Fusión ponderada + cross-encoder'],
  'No financial figures were extracted from this document.': ['Nenhum valor financeiro foi extraído deste documento.', 'No se extrajeron cifras financieras de este documento.'],
  'Figure': ['Valor', 'Cifra'],
  'Value': ['Valor', 'Valor'],
  'Page': ['Página', 'Página'],
  'Mark as checked': ['Marcar como conferido', 'Marcar como verificado'],
  'Reject': ['Rejeitar', 'Rechazar'],
  'Source text': ['Texto na fonte', 'Texto en la fuente'],
  'Loading…': ['Carregando…', 'Cargando…'],
  'Company not detected': ['Empresa não detectada', 'Empresa no detectada'],
  'Reprocess': ['Reprocessar', 'Reprocesar'],
  'Ask about this report': ['Perguntar sobre este relatório', 'Preguntar sobre este informe'],
  'Processing failed': ['Falha no processamento', 'Falló el procesamiento'],
  'Original document': ['Documento original', 'Documento original'],
  'Extracted text': ['Texto extraído', 'Texto extraído'],
  'Cited excerpt highlighted': ['Trecho citado destacado', 'Fragmento citado resaltado'],
  'Details': ['Detalhes', 'Detalles'],
  'File': ['Arquivo', 'Archivo'],
  'Size': ['Tamanho', 'Tamaño'],
  'Version': ['Versão', 'Versión'],
  'Search chunks': ['Trechos de busca', 'Fragmentos de búsqueda'],
  'Section chunks': ['Trechos de seção', 'Fragmentos de sección'],
  'Currency': ['Moeda', 'Moneda'],
  'Embedding model': ['Modelo de embedding', 'Modelo de embedding'],
  'OCR pages': ['Páginas com OCR', 'Páginas con OCR'],
  'n/a (no fixed pages)': ['n/d (sem páginas fixas)', 'n/d (sin páginas fijas)'],
  'Extracted content': ['Conteúdo extraído', 'Contenido extraído'],
  'Figures': ['Valores', 'Cifras'],
  'Page text': ['Texto da página', 'Texto de la página'],
  'Chunks on page': ['Trechos na página', 'Fragmentos en la página'],
  'Text is available once indexing finishes.': ['O texto fica disponível quando a indexação termina.', 'El texto está disponible cuando termina la indexación.'],
  'No section': ['Sem seção', 'Sin sección'],
  'tokens': ['tokens', 'tokens'],
  'Table': ['Tabela', 'Tabla'],
  'Instruction-like text': ['Texto que parece instrução', 'Texto que parece instrucción'],
  'No chunks on this page.': ['Nenhum trecho nesta página.', 'Ningún fragmento en esta página.'],
  'Delete this document? It disappears from search immediately.': ['Excluir este documento? Ele some da busca imediatamente.', '¿Eliminar este documento? Desaparece de la búsqueda de inmediato.'],
  'Delete document': ['Excluir documento', 'Eliminar documento'],
  // Chaves de API salvas na interface
  'API key': ['Chave de API', 'Clave de API'],
  'Server address': ['Endereço do servidor', 'Dirección del servidor'],
  'Saved encrypted on the server. It is never shown again unless you confirm your password.': ['Fica guardada cifrada no servidor. Só volta a aparecer se você confirmar sua senha.', 'Se guarda cifrada en el servidor. Solo vuelve a mostrarse si confirmas tu contraseña.'],
  'Where your Ollama server is running, for example http://localhost:11434.': ['Onde seu servidor está rodando, por exemplo http://localhost:11434.', 'Dónde se ejecuta tu servidor, por ejemplo http://localhost:11434.'],
  'Saved API key': ['Chave de API salva', 'Clave de API guardada'],
  'Hide': ['Ocultar', 'Ocultar'],
  'Show': ['Mostrar', 'Mostrar'],
  'Replace': ['Trocar', 'Cambiar'],
  'Remove': ['Remover', 'Quitar'],
  'Remove the saved key?': ['Remover a chave salva?', '¿Quitar la clave guardada?'],
  'Confirm your account password to view the key': ['Confirme a senha da sua conta para ver a chave', 'Confirma la contraseña de tu cuenta para ver la clave'],
  'Checking…': ['Conferindo…', 'Comprobando…'],
  'Confirm': ['Confirmar', 'Confirmar'],
  'Hidden again in {n} seconds.': ['Volta a ficar oculta em {n} segundos.', 'Se oculta de nuevo en {n} segundos.'],
  'New API key': ['Nova chave de API', 'Nueva clave de API'],
  'Paste your API key': ['Cole sua chave de API', 'Pega tu clave de API'],
  'Save': ['Salvar', 'Guardar'],
  'Only admins can change or view keys.': ['Só administradores podem trocar ou ver chaves.', 'Solo los administradores pueden cambiar o ver las claves.'],
  'Or add these to the server settings (.env) and restart the API:': ['Ou adicione isto nas configurações do servidor (.env) e reinicie a API:', 'O agrega esto a la configuración del servidor (.env) y reinicia la API:'],
  // Tour
  Next: ['Próximo', 'Siguiente'],
  Back: ['Voltar', 'Atrás'],
  'Skip tour': ['Pular tour', 'Saltar tour'],
  Finish: ['Concluir', 'Terminar'],
}

const Ctx = createContext<{
  lang: Lang
  setLang: (l: Lang) => void
  t: (s: string, vars?: Record<string, string | number>) => string
  /** Escolhe o texto pelo idioma atual: pick(en, pt, es). */
  pick: (en: string, pt: string, es: string) => string
}>({ lang: 'en', setLang: () => undefined, t: (s) => s, pick: (en) => en })

function detect(): Lang {
  try {
    const saved = localStorage.getItem(KEY)
    if (saved === 'en' || saved === 'pt' || saved === 'es') return saved
  } catch {
    /* sem armazenamento */
  }
  const n = navigator.language?.toLowerCase() ?? 'en'
  return n.startsWith('pt') ? 'pt' : n.startsWith('es') ? 'es' : 'en'
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(detect)
  useEffect(() => {
    document.documentElement.lang = lang === 'pt' ? 'pt-BR' : lang
  }, [lang])
  const setLang = useCallback((l: Lang) => {
    setLangState(l)
    try {
      localStorage.setItem(KEY, l)
    } catch {
      /* vale só para esta visita */
    }
  }, [])
  const t = useCallback(
    (s: string, vars?: Record<string, string | number>) => {
      const entry = T[s]
      let out = lang === 'en' || !entry ? s : entry[lang === 'pt' ? 0 : 1]
      if (vars) for (const [k, v] of Object.entries(vars)) out = out.replace(`{${k}}`, String(v))
      return out
    },
    [lang],
  )
  const pick = useCallback((en: string, pt: string, es: string) => (lang === 'pt' ? pt : lang === 'es' ? es : en), [lang])
  const value = useMemo(() => ({ lang, setLang, t, pick }), [lang, setLang, t, pick])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export const useI18n = () => useContext(Ctx)
