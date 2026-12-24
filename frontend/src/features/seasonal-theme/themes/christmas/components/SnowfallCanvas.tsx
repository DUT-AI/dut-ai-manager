import { useEffect, useRef } from 'react';
import type { SeasonalBackdropProps } from '../../../types/seasonal.types';

interface Particle {
  kind: 'snow' | 'gift';
  x: number;
  y: number;
  radius: number;
  vy: number;
  phase: number;
  alpha: number;
  rotation: number;
  rotationSpeed: number;
  giftColor: string;
  lightBgColor: string;
}

const FULL_PARTICLE_COUNT = 22;
const HEADER_PARTICLE_COUNT = 28;
const GIFT_BOX_COUNT = 3; // ~14% of 22 full-page particles
const HEADER_BAND_HEIGHT = 64;
const GIFT_COLORS = ['#e11d48', '#059669'] as const;
const LIGHT_BG_SNOW_COLORS = ['#60a5fa', '#93c5fd'] as const;

function createParticle(
  index: number,
  variant: 'full' | 'header',
  width: number,
  height: number,
  randomY: boolean,
): Particle {
  const isGift = variant === 'full' && index < GIFT_BOX_COUNT;
  return {
    kind: isGift ? 'gift' : 'snow',
    x: Math.random() * width,
    y: randomY ? Math.random() * height : -14,
    radius: isGift
      ? 4.4 + Math.random() * 1.4
      : variant === 'header'
        ? 1.6 + Math.random() * 2.1
        : 2.0 + Math.random() * 2.3,
    vy: isGift
      ? 0.45 + Math.random() * 0.35
      : variant === 'header'
        ? 0.35 + Math.random() * 0.45
        : 0.42 + Math.random() * 0.52,
    phase: Math.random() * Math.PI * 2,
    alpha: isGift ? 0.88 : 0.62 + Math.random() * 0.32,
    rotation: (Math.random() - 0.5) * 0.4,
    rotationSpeed: (Math.random() - 0.5) * 0.012,
    giftColor: GIFT_COLORS[index % GIFT_COLORS.length],
    lightBgColor: LIGHT_BG_SNOW_COLORS[index % LIGHT_BG_SNOW_COLORS.length],
  };
}

function drawGiftBox(ctx: CanvasRenderingContext2D, particle: Particle): void {
  const size = particle.radius * 2;
  const half = particle.radius;
  const ribbonWidth = Math.max(1.8, size * 0.2);

  ctx.save();
  ctx.translate(particle.x, particle.y);
  ctx.rotate(particle.rotation);
  ctx.globalAlpha = particle.alpha;
  ctx.shadowColor = 'rgba(15, 23, 42, 0.16)';
  ctx.shadowBlur = 4;

  // Gift body
  ctx.fillStyle = particle.giftColor;
  ctx.beginPath();
  ctx.roundRect(-half, -half, size, size, 2);
  ctx.fill();

  // Gold cross ribbons
  ctx.shadowBlur = 0;
  ctx.fillStyle = '#fde68a';
  ctx.fillRect(-ribbonWidth / 2, -half, ribbonWidth, size);
  ctx.fillRect(-half, -ribbonWidth / 2, size, ribbonWidth);

  // Top bow loops
  ctx.strokeStyle = '#fde68a';
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.ellipse(-half * 0.32, -half - 1.4, 2, 1.3, -0.35, 0, Math.PI * 2);
  ctx.ellipse(half * 0.32, -half - 1.4, 2, 1.3, 0.35, 0, Math.PI * 2);
  ctx.stroke();

  ctx.restore();
}

function drawSnowflake(
  ctx: CanvasRenderingContext2D,
  particle: Particle,
  variant: 'full' | 'header',
): void {
  const isOnDarkHeader = variant === 'header' || particle.y < HEADER_BAND_HEIGHT;

  ctx.save();
  ctx.globalAlpha = particle.alpha;

  if (!isOnDarkHeader) {
    ctx.shadowColor = 'rgba(15, 23, 42, 0.16)';
    ctx.shadowBlur = 3;
  }

  ctx.fillStyle = isOnDarkHeader ? '#e0f2fe' : particle.lightBgColor;
  ctx.beginPath();
  ctx.arc(particle.x, particle.y, particle.radius, 0, Math.PI * 2);
  ctx.fill();

  // Soft white inner core for crisp contrast on both dark and light surfaces
  ctx.shadowBlur = 0;
  ctx.fillStyle = '#ffffff';
  ctx.beginPath();
  ctx.arc(particle.x, particle.y, particle.radius * 0.46, 0, Math.PI * 2);
  ctx.fill();

  ctx.restore();
}

/**
 * Lightweight HTML5 2D canvas rendering gentle snowfall and festive mini gifts.
 * Automatically pauses animation frames when the browser tab is hidden.
 */
export function SnowfallCanvas({ variant }: SeasonalBackdropProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) {
      return undefined;
    }

    const ctx = canvas.getContext('2d');
    if (!ctx) {
      return undefined;
    }

    const count =
      variant === 'full' ? FULL_PARTICLE_COUNT : HEADER_PARTICLE_COUNT;
    let width = 1;
    let height = 1;
    let particles: Particle[] = [];
    let rafId: number | null = null;
    let isMounted = true;

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = Math.max(
        1,
        rect.width || (variant === 'full' ? window.innerWidth : 300),
      );
      height = Math.max(
        1,
        rect.height || (variant === 'full' ? window.innerHeight : 64),
      );

      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      for (let i = 0; i < particles.length; i += 1) {
        const p = particles[i];
        if (p.x > width) {
          p.x = Math.random() * width;
        }
        if (p.y > height) {
          p.y = Math.random() * height;
        }
      }
    };

    const tick = (timestamp: number) => {
      if (!isMounted || document.hidden) {
        rafId = null;
        return;
      }

      ctx.clearRect(0, 0, width, height);
      const timeSeconds = timestamp * 0.001;

      for (let i = 0; i < particles.length; i += 1) {
        const p = particles[i];
        p.y += p.vy;
        p.x += Math.sin(timeSeconds + p.phase) * 0.32;
        if (p.kind === 'gift') {
          p.rotation += p.rotationSpeed;
        }

        if (p.y > height + 16) {
          particles[i] = createParticle(i, variant, width, height, false);
        }

        if (p.kind === 'gift') {
          drawGiftBox(ctx, p);
        } else {
          drawSnowflake(ctx, p, variant);
        }
      }

      rafId = window.requestAnimationFrame(tick);
    };

    const startLoop = () => {
      if (isMounted && !document.hidden && rafId === null) {
        rafId = window.requestAnimationFrame(tick);
      }
    };

    const stopLoop = () => {
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId);
        rafId = null;
      }
    };

    const handleVisibilityChange = () => {
      if (document.hidden) {
        stopLoop();
      } else {
        startLoop();
      }
    };

    resize();
    particles = Array.from({ length: count }, (_, idx) =>
      createParticle(idx, variant, width, height, true),
    );
    startLoop();

    window.addEventListener('resize', resize);
    document.addEventListener('visibilitychange', handleVisibilityChange);

    return () => {
      isMounted = false;
      stopLoop();
      window.removeEventListener('resize', resize);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      ctx.clearRect(0, 0, width, height);
    };
  }, [variant]);

  const positionClass =
    variant === 'full'
      ? 'fixed inset-0 w-full h-full pointer-events-none z-40'
      : 'absolute inset-0 w-full h-full pointer-events-none z-0';

  return <canvas ref={canvasRef} className={positionClass} aria-hidden="true" />;
}
