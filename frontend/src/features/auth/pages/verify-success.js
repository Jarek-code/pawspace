import { createVerificationCard } from '@/components/auth/verification-card.js';
import { createAuthLayout } from '@/components/layout/auth-layout.js';
import { createBrandPanel } from '@/components/layout/brand-panel.js';
import { createButton } from '@/components/primitives/button.js';
import { h } from '@/lib/dom.js';
import { setSession } from '@/lib/storage.js';
import { confirmVerification } from '@/services/verification.js';

/**
 * D50 / M37 — Correo verificado.
 *
 * Confirma el enlace y muestra la sesión lista. La sesión se activa al pulsar
 * «Continuar al onboarding»; no se pide login.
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

  stage.append(
    createVerificationCard({
      icon: 'mail',
      overline: 'Verificando',
      title: 'Un momento…',
      children: h('p', { text: 'Estamos confirmando tu correo.' }),
    }),
  );

  confirmVerification(token)
    .then((data) => {
      if (!data.token_acceso) {
        router.navigate('/?next=%2Fonboarding%2Fespecie', { replace: true });
        return;
      }

      const continuar = createButton({
        label: 'Continuar al onboarding',
        size: 'lg',
        fullWidth: true,
        onClick: () => {
          setSession(
            {
              token_acceso: data.token_acceso,
              token_tipo: data.token_tipo,
              sesion_id: data.sesion_id,
              email: data.email,
              nombre: data.nombre,
              es_admin: false,
            },
            true,
          );
          router.navigate('/onboarding/especie', { replace: true });
        },
      });

      const card = createVerificationCard({
        icon: 'circle-check',
        tone: 'success',
        overline: 'Correo verificado',
        title: `${data.nombre}, tu correo fue verificado`,
        children: [
          h('p', { class: 'ps-verification-card__email', text: data.email || '' }),
          h('p', { text: 'Ya puedes continuar con el onboarding de tu mascota.' }),
          h(
            'div',
            { class: 'ps-verification-card__actions' },
            continuar.element,
            h('a', { class: 'ps-verification-card__link', href: '/' }, 'Volver a PawSpace'),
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
