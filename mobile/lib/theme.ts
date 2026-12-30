// mirrors DESIGN.md "Gig Poster". Keep in step with static/css/style.css :root.
export const colors = {
  bg: '#0D0B10', bg2: '#17141C', bg3: '#221E29', ink: '#000000', border: '#2C2734',
  text: '#F4F9E4', muted: '#B8B2C6',
  matcha: '#A1CA76', yellow: '#F2E52E', violet: '#9C57E7', violetText: '#D2B0FF', keylineRing: '#8A72AD',
  onFill: '#0D0B10', danger: '#FF8A5C',
} as const;

export const fonts = {
  display: 'GrenzeGotisch_800ExtraBold',
  label: 'SpaceGrotesk_700Bold', // + textTransform: 'uppercase', letterSpacing: 0.5
  body: 'Archivo_400Regular',
  bodyBold: 'Archivo_700Bold',
} as const;

export const radius = { structural: 0, pill: 999 } as const;

export const keyline = {
  sm: { violet: 2, ink: 1.5 },
  md: { violet: 3, ink: 2 },
  smActive: { violet: 5, ink: 1.5 },
  mdActive: { violet: 6, ink: 2 },
} as const;

export const type = {
  title: { fontFamily: fonts.display, fontSize: 32, color: colors.text },
  section: { fontFamily: fonts.label, fontSize: 13, letterSpacing: 1.2, textTransform: 'uppercase' as const, color: colors.text },
  body: { fontFamily: fonts.body, fontSize: 16, lineHeight: 24, color: colors.text },
};
