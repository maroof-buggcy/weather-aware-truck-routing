import overpassFont from '@fontsource-variable/overpass/files/overpass-latin-wght-normal.woff2';
import { createTheme } from '@mui/material/styles';

export const colors = {
    highwayGreen: '#0e5a3a',
    signWhite: '#ffffff',
    asphalt: '#22272b',
    concrete: '#edefea',
    laneYellow: '#f5b700',
    shoulderGrey: '#9aa3a8',
};

export const theme = createTheme({
    palette: {
        primary: { main: colors.highwayGreen },
        secondary: { main: colors.laneYellow, contrastText: colors.asphalt },
        text: { primary: colors.asphalt },
        background: { default: colors.concrete },
    },
    typography: {
        fontFamily: '"Overpass Variable", system-ui, sans-serif',
        button: { textTransform: 'none', fontWeight: 700 },
        h1: { fontSize: '1.6rem', fontWeight: 800, lineHeight: 1.15 },
        h2: { fontSize: '1.1rem', fontWeight: 700 },
    },
    shape: { borderRadius: 6 },
    components: {
        MuiCssBaseline: {
            styleOverrides: {
                // Overpass leaves more room under its letters than above, so text sat high.
                '@font-face': {
                    fontFamily: 'Overpass Variable',
                    fontWeight: '100 900',
                    fontDisplay: 'swap',
                    src: `url(${overpassFont}) format('woff2')`,
                    ascentOverride: '98%',
                    descentOverride: '28%',
                    lineGapOverride: '0%',
                },
                body: { fontVariantNumeric: 'tabular-nums' },
            },
        },
    },
});
