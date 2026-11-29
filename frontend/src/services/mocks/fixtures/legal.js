/**
 * Contenido legal de demostración.
 *
 * La estructura es provisional: cuando se fusione `origin/seguridad/u4` se
 * decidirá si la API normaliza `documento_legal_version.contenido` a este JSON
 * o si el frontend parsea el texto con marcadores.
 */
export const legalDocuments = {
  terminos: {
    documento: {
      slug: 'terminos',
      titulo: 'Términos de uso',
      descripcion: 'Reglas para usar PawSpace y cuidar la cuenta de tu mascota.',
    },
    temas: [
      {
        slug: 'uso-del-servicio',
        titulo: 'Uso del servicio',
        intro:
          'Estas reglas explican cómo funciona PawSpace y qué esperamos de ti al usar la cuenta de tu mascota.',
        subtemas: [
          {
            slug: 'cuenta-y-mascota',
            titulo: 'Cuenta y mascota',
            lead: 'Estas reglas explican cómo crear y cuidar la cuenta de tu mascota, y qué esperamos de ti cuando usas PawSpace.',
            apartados: [
              {
                slug: 'requisitos',
                titulo: '1. Requisitos',
                parrafos: [
                  'Para abrir la cuenta de una mascota necesitas ser mayor de edad y aceptar estos términos. La persona que administra la cuenta responde por la información que registra y por el uso que se le da.',
                ],
                lista: [
                  'Tener al menos 18 años.',
                  'Usar datos veraces y mantenerlos actualizados.',
                  'Mantener una sola cuenta por persona y mascota.',
                ],
              },
              {
                slug: 'seguridad-de-la-cuenta',
                titulo: '2. Seguridad de la cuenta',
                parrafos: [
                  'Tú eliges la contraseña y administras el acceso. Si detectas actividad extraña, cambia la contraseña y cierra las sesiones abiertas desde Ajustes.',
                  'Compartir la cuenta con otras personas puede poner en riesgo a tu mascota y a la comunidad.',
                ],
                aviso: {
                  titulo: 'Tú decides qué compartes',
                  texto:
                    'Puedes cambiar la visibilidad de tu mascota y de sus publicaciones desde Ajustes en cualquier momento.',
                },
              },
              {
                slug: 'cierre-de-la-cuenta',
                titulo: '3. Cierre de la cuenta',
                parrafos: [
                  'Puedes cerrar la cuenta de tu mascota desde Ajustes. Si la eliminas, borramos su perfil y el contenido asociado, salvo lo que debamos conservar por obligaciones legales o para resolver reportes abiertos.',
                ],
              },
            ],
          },
          {
            slug: 'contenido-que-publicas',
            titulo: 'Contenido que publicas',
            lead: 'Lo que publicas representa a tu mascota y a la comunidad. Publica solo contenido que puedas compartir.',
            apartados: [
              {
                slug: 'tu-contenido',
                titulo: '1. Tu contenido',
                parrafos: [
                  'Eres responsable de las fotos, textos, historias y comentarios que publicas. No publiques contenido ilegal, engañoso, violento o que vulnere derechos de otras personas.',
                ],
              },
              {
                slug: 'permisos',
                titulo: '2. Permisos',
                parrafos: [
                  'Nos autorizas a mostrar tu contenido dentro de PawSpace y a conservarlo mientras la cuenta esté activa. No vendemos tu contenido a terceros.',
                ],
              },
              {
                slug: 'contenido-de-otras-personas',
                titulo: '3. Contenido de otras personas',
                parrafos: [
                  'Si usas una foto o un texto que no es tuyo, asegúrate de tener permiso. Si alguien reporta tu contenido, podemos revisarlo y limitar su visibilidad.',
                ],
              },
            ],
          },
        ],
      },
      {
        slug: 'conducta',
        titulo: 'Conducta',
        intro:
          'PawSpace es un espacio cálido para compartir. La conducta de cada persona y mascota mantiene ese ambiente.',
        subtemas: [
          {
            slug: 'convivencia',
            titulo: 'Convivencia',
            lead: 'Trata a las demás personas y mascotas con respeto, incluso cuando no estés de acuerdo.',
            apartados: [
              {
                slug: 'trato-respetuoso',
                titulo: '1. Trato respetuoso',
                parrafos: [
                  'No se permite el acoso, las amenazas, la discriminación ni los ataques dirigidos. Si ves una conducta así, puedes reportarla desde la publicación o el perfil.',
                ],
              },
              {
                slug: 'spam-y-enganos',
                titulo: '2. Spam y engaños',
                parrafos: [
                  'No uses PawSpace para enviar spam, crear perfiles falsos o pedir datos personales o dinero. Las cuentas que lo hagan pueden ser limitadas.',
                ],
              },
            ],
          },
          {
            slug: 'moderacion',
            titulo: 'Moderación',
            lead: 'Podemos revisar contenido reportado y tomar medidas para proteger a la comunidad.',
            apartados: [
              {
                slug: 'revisiones',
                titulo: '1. Revisiones',
                parrafos: [
                  'Un reporte no elimina contenido automáticamente. Revisamos el contexto y la información disponible antes de decidir.',
                ],
              },
              {
                slug: 'decisiones',
                titulo: '2. Decisiones',
                parrafos: [
                  'Podemos ocultar, limitar o eliminar contenido, y suspender cuentas cuando sea necesario. Cuando corresponda, te avisaremos y podrás apelar.',
                ],
              },
              {
                slug: 'apelaciones',
                titulo: '3. Apelaciones',
                parrafos: [
                  'Si no estás de acuerdo con una decisión, puedes apelarla desde Ajustes > Seguridad. Revisaremos la apelación por separado.',
                ],
              },
            ],
          },
        ],
      },
      {
        slug: 'suspension-y-cierre',
        titulo: 'Suspensión y cierre',
        intro: 'Estas reglas explican cuándo podemos limitar una cuenta y cómo puedes cerrarla tú.',
        subtemas: [
          {
            slug: 'suspension',
            titulo: 'Suspensión',
            lead: 'Podemos suspender una cuenta que incumpla estos términos o ponga en riesgo a otras personas.',
            apartados: [
              {
                slug: 'motivos',
                titulo: '1. Motivos',
                parrafos: [
                  'Los motivos incluyen acoso, spam, suplantación, contenido ilegal o intentos de dañar el servicio. La suspensión puede ser temporal o indefinida.',
                ],
              },
              {
                slug: 'duracion',
                titulo: '2. Duración',
                parrafos: [
                  'La duración depende de la gravedad y de si hay reincidencia. Si la cuenta está suspendida, no podrá publicar, comentar ni enviar mensajes.',
                ],
              },
              {
                slug: 'aviso',
                titulo: '3. Aviso',
                parrafos: [
                  'Cuando sea posible, avisaremos a la persona administradora y explicaremos cómo apelar. No avisaremos cuando la ley o la seguridad lo impidan.',
                ],
              },
            ],
          },
          {
            slug: 'eliminacion-de-la-cuenta',
            titulo: 'Eliminación de la cuenta',
            lead: 'Puedes eliminar la cuenta de tu mascota desde Ajustes en cualquier momento.',
            apartados: [
              {
                slug: 'como-eliminar',
                titulo: '1. Cómo eliminar',
                parrafos: [
                  'Entra a Ajustes > Cuenta y elige eliminar la cuenta. La acción es permanente y requiere confirmar el handle de la mascota.',
                ],
              },
              {
                slug: 'que-se-borra',
                titulo: '2. Qué se borra',
                parrafos: [
                  'Borramos el perfil, las publicaciones, las historias y el contenido asociado. También cerramos las sesiones activas.',
                ],
              },
              {
                slug: 'que-conservamos',
                titulo: '3. Qué conservamos',
                parrafos: [
                  'Podemos conservar registros mínimos para cumplir obligaciones legales, resolver reportes abiertos o prevenir abusos. No los usamos para publicidad.',
                ],
              },
            ],
          },
        ],
      },
    ],
  },
  privacidad: {
    documento: {
      slug: 'privacidad',
      titulo: 'Aviso de privacidad',
      descripcion: 'Cómo usamos y protegemos la información de la persona y de su mascota.',
    },
    temas: [
      {
        slug: 'datos-que-recopilamos',
        titulo: 'Datos que recopilamos',
        intro:
          'Recopilamos solo la información necesaria para que la cuenta de tu mascota funcione.',
        subtemas: [
          {
            slug: 'datos-de-la-mascota',
            titulo: 'Datos de la mascota',
            lead: 'Así usamos la información del perfil de tu mascota para que su cuenta funcione y para mantener segura a la comunidad.',
            apartados: [
              {
                slug: 'datos-del-perfil',
                titulo: '1. Datos del perfil',
                parrafos: [
                  'Guardamos el nombre, la especie, la raza, la edad y la foto que eliges para tu mascota. También el handle público y la biografía que decidas escribir.',
                ],
                lista: [
                  'Nombre y handle públicos.',
                  'Especie, raza y edad.',
                  'Foto y biografía que tú eliges.',
                ],
              },
              {
                slug: 'contenido-e-interacciones',
                titulo: '2. Contenido e interacciones',
                parrafos: [
                  'Cuando publicas, comentas o reaccionas, guardamos esa actividad para mostrarla en el feed y en el perfil. No usamos el contenido de tus mensajes para publicidad.',
                ],
                aviso: {
                  titulo: 'Tú decides qué compartes',
                  texto:
                    'Puedes cambiar la visibilidad de tu mascota y de sus publicaciones desde Ajustes en cualquier momento.',
                },
              },
              {
                slug: 'conservacion',
                titulo: '3. Conservación',
                parrafos: [
                  'Conservamos los datos mientras la cuenta esté activa. Si eliminas la cuenta, borramos el perfil y el contenido asociado, salvo lo que debamos conservar por obligaciones legales o reportes abiertos.',
                ],
              },
            ],
          },
        ],
      },
      {
        slug: 'uso-de-la-informacion',
        titulo: 'Uso de la información',
        intro:
          'Usamos la información para operar PawSpace, proteger a la comunidad y mejorar la experiencia.',
        subtemas: [
          {
            slug: 'contenido-e-interacciones',
            titulo: 'Contenido e interacciones',
            lead: 'La actividad de tu mascota ayuda a mostrar su perfil, sus historias y las publicaciones de las mascotas que sigue.',
            apartados: [
              {
                slug: 'actividad',
                titulo: '1. Actividad',
                parrafos: [
                  'Usamos la actividad para ordenar el feed, mostrar contadores y sugerir contenido. No vendemos datos personales a terceros.',
                ],
              },
              {
                slug: 'mensajes',
                titulo: '2. Mensajes',
                parrafos: [
                  'Los mensajes se guardan para entregarlos y mantener la seguridad. No los usamos para publicidad.',
                ],
              },
              {
                slug: 'visibilidad',
                titulo: '3. Visibilidad',
                parrafos: [
                  'Puedes cambiar la visibilidad de tu mascota y de sus publicaciones desde Ajustes. Las preferencias de privacidad se aplican a las pantallas públicas.',
                ],
              },
            ],
          },
        ],
      },
      {
        slug: 'conservacion',
        titulo: 'Conservación',
        intro:
          'Conservamos la información durante el tiempo necesario para operar la cuenta y cumplir obligaciones.',
        subtemas: [
          {
            slug: 'conservacion',
            titulo: 'Conservación',
            lead: 'Cuando eliminas la cuenta, borramos el perfil y el contenido asociado. Algunos registros pueden conservarse por obligaciones legales.',
            apartados: [
              {
                slug: 'cuenta-activa',
                titulo: '1. Cuenta activa',
                parrafos: [
                  'Mientras la cuenta esté activa, conservamos los datos necesarios para el perfil, el feed, los mensajes y la seguridad.',
                ],
              },
              {
                slug: 'eliminacion',
                titulo: '2. Eliminación',
                parrafos: [
                  'Al eliminar la cuenta, borramos el perfil y el contenido asociado, y cerramos las sesiones activas.',
                ],
              },
              {
                slug: 'obligaciones-legales',
                titulo: '3. Obligaciones legales',
                parrafos: [
                  'Podemos conservar registros mínimos para cumplir obligaciones legales, resolver reportes abiertos o prevenir abusos. No los usamos para publicidad.',
                ],
              },
            ],
          },
        ],
      },
    ],
  },
};
