export function formatDuration(seconds: number): string {
    const totalMinutes = Math.round(seconds / 60);
    const hours = Math.floor(totalMinutes / 60);
    const minutes = totalMinutes % 60;
    if (hours === 0) {
        return `${minutes} min`;
    }
    return `${hours} h ${minutes} min`;
}

export function formatMiles(miles: number): string {
    return `${Math.round(miles).toLocaleString()} mi`;
}

export function formatDateTime(isoText: string): string {
    return new Date(isoText).toLocaleString(undefined, {
        weekday: 'short',
        hour: 'numeric',
        minute: '2-digit',
        timeZoneName: 'short',
    });
}

export function formatWind(mph: number): string {
    return `${Math.round(mph * 10) / 10} mph`;
}
