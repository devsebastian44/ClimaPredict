// Temporizador de sondeo seguro (docs/09):
// - No lanza una nueva petición si la anterior sigue pendiente.
// - Se pausa automáticamente cuando la pestaña está oculta.
// - Reanuda inmediatamente cuando vuelve a ser visible.

export interface ControlSondeo {
  detener: () => void;
  ejecutarAhora: () => void;
}

export function iniciarSondeo(
  tarea: () => Promise<void>,
  intervaloMs: number,
): ControlSondeo {
  let activo = true;
  let enCurso = false;
  let temporizador: number | undefined;

  const ejecutar = async () => {
    if (!activo || enCurso || document.hidden) return;
    enCurso = true;
    try {
      await tarea();
    } finally {
      enCurso = false;
    }
  };

  const programar = () => {
    if (temporizador !== undefined) {
      window.clearInterval(temporizador);
    }
    temporizador = window.setInterval(() => {
      void ejecutar();
    }, intervaloMs);
  };

  const alCambiarVisibilidad = () => {
    if (!document.hidden) {
      void ejecutar();
    }
  };

  document.addEventListener('visibilitychange', alCambiarVisibilidad);
  void ejecutar();
  programar();

  return {
    detener: () => {
      activo = false;
      if (temporizador !== undefined) {
        window.clearInterval(temporizador);
      }
      document.removeEventListener('visibilitychange', alCambiarVisibilidad);
    },
    ejecutarAhora: () => {
      void ejecutar();
    },
  };
}
