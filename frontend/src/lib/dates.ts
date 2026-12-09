// <input type="datetime-local"> wants "2026-12-09T14:00" in the user's own time.
export function toDateTimeInputValue(date: Date): string {
    const offsetMilliseconds = date.getTimezoneOffset() * 60_000;
    const local = new Date(date.getTime() - offsetMilliseconds);
    return local.toISOString().slice(0, 16);
}

export function nextFullHour(): Date {
    const date = new Date();
    date.setHours(date.getHours() + 1, 0, 0, 0);
    return date;
}

export function daysFromNow(days: number): Date {
    const date = new Date();
    date.setDate(date.getDate() + days);
    return date;
}
