// Service worker minimo: permite instalar FLOTAPP como app en el telefono.
// No guarda en cache respuestas de la API (traen datos de la flota y requieren sesion).
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
