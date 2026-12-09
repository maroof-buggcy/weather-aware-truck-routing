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
                body: { fontVariantNumeric: 'tabular-nums' },
            },
        },
    },
});
