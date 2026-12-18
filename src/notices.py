"""Vérification facultative de PaqLift, sans attente du réseau à la fermeture."""
from PyQt5.QtCore import QTimer, QUrl
from PyQt5.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
import releases


def checked_version(current, raw):
    if not raw or len(raw)>4096:
        return None
    try:
        result = releases.check(current,lambda _name,_limit:raw)
        return result[0] if result else None
    except (ValueError,RecursionError,TypeError):
        return None


def check(parent, current, notify):
    manager = QNetworkAccessManager(parent)
    url = QUrl("https://"+releases.HOST+releases.PREFIX+"latest.json")
    request = QNetworkRequest(url)
    request.setAttribute(QNetworkRequest.RedirectPolicyAttribute,QNetworkRequest.ManualRedirectPolicy)
    request.setRawHeader(b"Cache-Control",b"no-cache")
    request.setRawHeader(b"User-Agent",b"PaqLift")
    reply = manager.get(request)
    reply.setReadBufferSize(4097)
    timer = QTimer(reply)
    timer.setSingleShot(True)
    timer.timeout.connect(reply.abort)
    timer.start(12000)

    def finish():
        timer.stop()
        if (reply.error()==QNetworkReply.NoError and reply.url()==url
                and reply.attribute(QNetworkRequest.HttpStatusCodeAttribute)==200):
            version = checked_version(current,bytes(reply.readAll()))
            if version:
                notify(version)
        manager.deleteLater()

    reply.readyRead.connect(lambda:reply.abort() if reply.bytesAvailable()>4096 else None)
    reply.finished.connect(finish)
