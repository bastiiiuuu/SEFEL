/**
 * SEFEL Executive Glass Design System - Central Tokens
 * Definido en base a las especificaciones oficiales:
 * - Modo Oscuro: Executive Glass (Fondos #121416, #191C1F, Superficies rgba(36,39,43,0.65))
 * - Modo Claro: Frosted Pearl (Fondos #F1F2F4, #E7E9EC, Superficies rgba(255,255,255,0.75))
 * - Rojo Corporativo Oficial: Carmín Institucional (#A6252D)
 * - Paleta de Gráficas: Carmín (#A6252D), Azul Acero (#758C9C), Verde Salvia (#739889), Arena (#B6A078), Malva (#8B799E)
 */

export const tokens = {
  colors: {
    brand: {
      red: '#A6252D',
      redHover: '#C2313A',
      redActive: '#8B1E25',
      redLight: 'rgba(166, 37, 45, 0.12)',
      redGlow: 'rgba(166, 37, 45, 0.30)',
      redBorder: 'rgba(166, 37, 45, 0.40)',
    },
    dark: {
      bg: '#121416',
      bgSecondary: '#191C1F',
      surface: 'rgba(36, 39, 43, 0.65)',
      surfaceHover: 'rgba(46, 51, 57, 0.75)',
      surfaceActive: 'rgba(56, 62, 70, 0.85)',
      surfaceElevated: '#282C30',
      border: 'rgba(255, 255, 255, 0.10)',
      borderHover: 'rgba(255, 255, 255, 0.20)',
      borderActive: 'rgba(166, 37, 45, 0.50)',
      textPrimary: '#E6E8EB',
      textSecondary: '#A1A6AD',
      textMuted: '#707780',
    },
    light: {
      bg: '#F1F2F4',
      bgSecondary: '#E7E9EC',
      surface: 'rgba(255, 255, 255, 0.75)',
      surfaceHover: 'rgba(245, 247, 250, 0.90)',
      surfaceActive: 'rgba(235, 238, 242, 1.0)',
      surfaceElevated: '#FFFFFF',
      border: '#D6D9DD',
      borderHover: '#B8BCC2',
      borderActive: 'rgba(166, 37, 45, 0.50)',
      textPrimary: '#292D32',
      textSecondary: '#707780',
      textMuted: '#9AA0A6',
    },
    charts: {
      carmine: '#A6252D',
      steelBlue: '#758C9C',
      sageGreen: '#739889',
      sand: '#B6A078',
      mauve: '#8B799E',
      graphite: '#4A525A',
    },
    status: {
      success: '#739889',
      successLight: 'rgba(115, 152, 137, 0.15)',
      warning: '#B6A078',
      warningLight: 'rgba(182, 160, 120, 0.15)',
      error: '#A6252D',
      errorLight: 'rgba(166, 37, 45, 0.15)',
      info: '#758C9C',
      infoLight: 'rgba(117, 140, 156, 0.15)',
    },
  },
  blur: {
    sm: 'blur(8px)',
    md: 'blur(16px)',
    lg: 'blur(24px)',
    xl: 'blur(32px)',
  },
  shadows: {
    glassDark: '0 8px 32px 0 rgba(0, 0, 0, 0.35)',
    glassLight: '0 8px 32px 0 rgba(0, 0, 0, 0.06)',
    cardDark: '0 4px 20px -2px rgba(0, 0, 0, 0.40)',
    cardLight: '0 4px 20px -2px rgba(0, 0, 0, 0.05)',
  },
} as const;
