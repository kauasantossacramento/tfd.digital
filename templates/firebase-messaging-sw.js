{% load static %}/* TFD.Digital — Service Worker do Firebase Cloud Messaging.
 * Arquivo exigido pelo SDK do Firebase Web para exibir push com o app em
 * segundo plano (aba fechada/minimizada). Separado do sw.js principal
 * (que cuida do cache do PWA) para não misturar as duas responsabilidades.
 * Só faz algo quando o município configurou as chaves Web do Firebase.
 */
importScripts("{{ request.scheme }}://{{ request.get_host }}{% static 'js/vendor/firebase-app-compat.js' %}");
importScripts("{{ request.scheme }}://{{ request.get_host }}{% static 'js/vendor/firebase-messaging-compat.js' %}");

{% if firebase_configurado %}
firebase.initializeApp({{ firebase_web_config_json|safe }});
const messaging = firebase.messaging();

messaging.onBackgroundMessage(function (payload) {
  const titulo = (payload.notification && payload.notification.title) || "{{ config.nome_programa }}";
  const corpo = (payload.notification && payload.notification.body) || "";
  self.registration.showNotification(titulo, { body: corpo, icon: "/static/img/icons/icon-192.png" });
});
{% endif %}
