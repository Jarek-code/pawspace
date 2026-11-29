import { createVerificationCard } from '@/components/auth/verification-card.js';
import { createAuthLayout } from '@/components/layout/auth-layout.js';
import { createBrandPanel } from '@/components/layout/brand-panel.js';
import { createButton } from '@/components/primitives/button.js';
import { h } from '@/lib/dom.js';
import { confirmVerification } from '@/services/verification.js';

/**
 * D50 / M37 — Correo verificado.
 *
 * La persona llega desde el enlace del correo. En mocks el token se valida
 * contra `pendingVerification`; en la API real lo validará el backend.
 */
export function createPage({ router, query } = {}) {
  const token = query?.get('token') || '';
  const stage = h('div', { class: 'ps-verification-stage' });

  const layout = createAuthLayout({
    brand: createBrandPanel(),
    children: stage,
  });

  if (!token) {
    router.navigate('/verificar-correo/error', { replace: true });
    return layout;
  }

  const loading = createVerificationCard({
    icon: 'mail',
    overline: 'Verificando',
    title: 'Un momento…',
    children: h('p', { text: 'Estamos confirmando tu correo.' }),
  });

  stage.append(loading);

  confirmVerification(token)
    .then((data) => {
      const login = createButton({
        label: 'Ir a iniciar sesión',
        size: 'lg',
        fullWidth: true,
        onClick: () =>
          router.navigate('/?next=%2Fonboarding%2Fespecie&verificado=1', { replace: true }),
      });

      const title = data.nombre
        ? `${data.nombre}, tu correo fue verificado`
        : 'Tu correo fue verificado';

      const card = createVerificationCard({
        icon: 'circle-check',
        tone: 'success',
        overline: 'Correo verificado',
        title,
        children: [
          h('p', { class: 'ps-verification-card__email', text: data.email || '' }),
          h('p', {
            text: 'Ya puedes iniciar sesión para continuar con el onboarding de tu mascota.',
          }),
          h(
            'div',
            { class: 'ps-verification-card__actions' },
            login.element,
            h(
              'a',
              {
                class: 'ps-verification-card__link',
                href: '/?next=%2Fonboarding%2Fespecie',
              },
              'Volver a PawSpace',
            ),
          ),
        ],
      });

      stage.replaceChildren(card);
    })
    .catch(() => {
      router.navigate('/verificar-correo/error', { replace: true });
    });

  return layout;
}
