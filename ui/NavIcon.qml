import QtQuick

// Ikony menu rysowane wektorowo (bez zależności od czcionek): home, browse, import, refresh, settings, plus
Canvas {
    id: icon
    property string kind: ""
    property color iconColor: "#ffffff"
    width: 16
    height: 16
    onKindChanged: requestPaint()
    onIconColorChanged: requestPaint()

    onPaint: {
        var ctx = getContext("2d")
        ctx.reset()
        ctx.strokeStyle = iconColor
        ctx.fillStyle = iconColor
        ctx.lineWidth = 1.5
        ctx.lineCap = "round"
        ctx.lineJoin = "round"

        if (kind === "home") {
            ctx.strokeRect(2, 2, 5, 5)
            ctx.strokeRect(9, 2, 5, 5)
            ctx.strokeRect(2, 9, 5, 5)
            ctx.strokeRect(9, 9, 5, 5)
        } else if (kind === "browse") {
            ctx.beginPath(); ctx.arc(6.5, 6.5, 4.5, 0, 2 * Math.PI); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(10, 10); ctx.lineTo(14, 14); ctx.stroke()
        } else if (kind === "import") {
            ctx.beginPath(); ctx.moveTo(8, 2); ctx.lineTo(8, 10); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(4.5, 6.5); ctx.lineTo(8, 10); ctx.lineTo(11.5, 6.5); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(2, 10); ctx.lineTo(2, 14); ctx.lineTo(14, 14); ctx.lineTo(14, 10); ctx.stroke()
        } else if (kind === "refresh") {
            ctx.beginPath(); ctx.arc(8, 8, 5.5, 0.8, 5.6); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(12.6, 2.6); ctx.lineTo(12.4, 5.9); ctx.lineTo(9.2, 5.6); ctx.stroke()
        } else if (kind === "settings") {
            ctx.beginPath(); ctx.moveTo(2, 4); ctx.lineTo(14, 4); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(2, 8); ctx.lineTo(14, 8); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(2, 12); ctx.lineTo(14, 12); ctx.stroke()
            ctx.beginPath(); ctx.arc(5, 4, 1.8, 0, 2 * Math.PI); ctx.fill()
            ctx.beginPath(); ctx.arc(11, 8, 1.8, 0, 2 * Math.PI); ctx.fill()
            ctx.beginPath(); ctx.arc(6, 12, 1.8, 0, 2 * Math.PI); ctx.fill()
        } else if (kind === "plus") {
            ctx.beginPath(); ctx.moveTo(8, 3); ctx.lineTo(8, 13); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(3, 8); ctx.lineTo(13, 8); ctx.stroke()
        }
    }
}
