// Spalten je Zeile: Schlüssel, de, en, fr, es, it. %s sind Platzhalter in fester Reihenfolge.
const STRING_TABLE = `
settings|Einstellungen|Settings|Réglages|Ajustes|Impostazioni
done|Fertig|Done|Terminé|Listo|Fine
mergeToggle|PDFs zusammenführen|Merge PDFs|Fusionner des PDF|Combinar PDF|Unisci PDF
open|Öffnen|Open|Ouvrir|Abrir|Apri
reveal|Im Ordner zeigen|Show in folder|Afficher dans le dossier|Mostrar en la carpeta|Mostra nella cartella
pick|Dateien wählen|Choose files|Choisir des fichiers|Elegir archivos|Scegli file
paste|Aus Zwischenablage|From clipboard|Depuis le presse-papiers|Desde el portapapeles|Dagli appunti
cancel|Abbrechen|Cancel|Annuler|Cancelar|Annulla
dropTitle|Dateien hier ablegen|Drop files here|Déposez les fichiers ici|Suelte los archivos aquí|Trascina qui i file
dropSub|PDF, PNG, JPG, TIFF, BMP. Einfügen mit Strg/⌘+V|PDF, PNG, JPG, TIFF, BMP. Paste with Ctrl/⌘+V|PDF, PNG, JPG, TIFF, BMP. Coller avec Ctrl/⌘+V|PDF, PNG, JPG, TIFF, BMP. Pegar con Ctrl/⌘+V|PDF, PNG, JPG, TIFF, BMP. Incolla con Ctrl/⌘+V
mergeDropTitle|PDFs zum Zusammenführen ablegen|Drop PDFs to merge|Déposez les PDF à fusionner|Suelte los PDF que quiere combinar|Trascina i PDF da unire
mergeDropSub|Die Reihenfolge der Dateien bestimmt die Seitenfolge|File order sets the page order|L’ordre des fichiers détermine celui des pages|El orden de los archivos fija el de las páginas|L’ordine dei file determina quello delle pagine
ready|Bereit|Ready|Prêt|Listo|Pronto
failed|Fehler|Error|Erreur|Error|Errore
cancelled|Abgebrochen|Cancelled|Annulé|Cancelado|Annullato
loadingFile|Datei wird geladen …|Loading file …|Chargement du fichier …|Cargando archivo …|Caricamento del file …
stageText|Text wird gelesen: Seite %s von %s|Reading text: page %s of %s|Lecture du texte : page %s sur %s|Leyendo texto: página %s de %s|Lettura del testo: pagina %s di %s
stageOcr|Texterkennung: Seite %s von %s|Recognizing text: page %s of %s|Reconnaissance : page %s sur %s|Reconociendo texto: página %s de %s|Riconoscimento: pagina %s di %s
stageBuild|Dokument wird geschrieben …|Writing document …|Écriture du document …|Escribiendo documento …|Scrittura del documento …
doneOne|Fertig: %s|Done: %s|Terminé : %s|Listo: %s|Fatto: %s
doneMany|Fertig: %s Dokumente|Done: %s documents|Terminé : %s documents|Listo: %s documentos|Fatto: %s documenti
batchTitle|Mehrere Dateien|Several files|Plusieurs fichiers|Varios archivos|Più file
batchText|%s Dateien ausgewählt. Wie soll umgewandelt werden?|%s files selected. How should they be converted?|%s fichiers sélectionnés. Comment les convertir ?|%s archivos seleccionados. ¿Cómo convertirlos?|%s file selezionati. Come convertirli?
batchMerge|Ein Dokument|One document|Un document|Un documento|Un documento
batchSeparate|Je ein Dokument|One each|Un par fichier|Uno por archivo|Uno per file
mergeTitle|PDFs zusammenführen|Merge PDFs|Fusionner des PDF|Combinar PDF|Unisci PDF
mergeText|%s PDFs. Text erkennen oder nur als PDF speichern?|%s PDFs. Recognize text or just save as PDF?|%s PDF. Reconnaître le texte ou seulement enregistrer en PDF ?|%s PDF. ¿Reconocer el texto o solo guardar como PDF?|%s PDF. Riconoscere il testo o salvare solo come PDF?
mergeRecognize|Erkennen|Recognize|Reconnaître|Reconocer|Riconosci
mergeSave|Als PDF speichern|Save as PDF|Enregistrer en PDF|Guardar como PDF|Salva come PDF
mergedName|Zusammengefuehrt|Merged|Fusionne|Combinado|Unito
chooseFolder|Zielordner wählen|Choose destination folder|Choisir le dossier de destination|Elegir carpeta de destino|Scegli la cartella di destinazione
filterAll|PDF oder Bild|PDF or image|PDF ou image|PDF o imagen|PDF o immagine
filterPdf|PDF|PDF|PDF|PDF|PDF
errNoContent|Im Dokument wurde kein Text erkannt.|No text was recognized in the document.|Aucun texte reconnu dans le document.|No se reconoció texto en el documento.|Nessun testo riconosciuto nel documento.
errUnsupported|Dieser Dateityp wird nicht unterstützt.|This file type is not supported.|Ce type de fichier n’est pas pris en charge.|Este tipo de archivo no es compatible.|Questo tipo di file non è supportato.
errMergeOnlyPdf|Zusammenführen geht nur mit PDFs.|Only PDFs can be merged.|Seuls les PDF peuvent être fusionnés.|Solo se pueden combinar PDF.|Si possono unire solo PDF.
errTooLarge|Die Datei ist zu groß oder hat zu viele Seiten (höchstens 1000 Seiten, 120 Megapixel je Seite).|The file is too large or has too many pages (at most 1000 pages, 120 megapixels per page).|Le fichier est trop volumineux ou comporte trop de pages (1000 pages au maximum, 120 mégapixels par page).|El archivo es demasiado grande o tiene demasiadas páginas (máximo 1000 páginas, 120 megapíxeles por página).|Il file è troppo grande o ha troppe pagine (al massimo 1000 pagine, 120 megapixel per pagina).
errChecksum|Die heruntergeladene Sprachdatei ist beschädigt oder wurde verändert und wurde verworfen.|The downloaded language file is damaged or was altered and has been discarded.|Le fichier de langue téléchargé est endommagé ou a été modifié ; il a été supprimé.|El archivo de idioma descargado está dañado o fue alterado y se ha descartado.|Il file di lingua scaricato è danneggiato o è stato alterato ed è stato scartato.
errNoClipboardImage|In der Zwischenablage ist kein Bild.|There is no image on the clipboard.|Le presse-papiers ne contient pas d’image.|No hay ninguna imagen en el portapapeles.|Negli appunti non c’è alcuna immagine.
errClipboard|Zugriff verweigert. Bitte mit Strg/⌘+V einfügen.|Access denied. Please paste with Ctrl/⌘+V.|Accès refusé. Collez avec Ctrl/⌘+V.|Acceso denegado. Pegue con Ctrl/⌘+V.|Accesso negato. Incolla con Ctrl/⌘+V.
tabGeneral|Allgemein|General|Général|General|Generale
tabOutput|Ausgabe|Output|Sortie|Salida|Output
tabText|Text|Text|Texte|Texto|Testo
language|Sprache|Language|Langue|Idioma|Lingua
theme|Erscheinungsbild|Appearance|Apparence|Apariencia|Aspetto
themeSystem|System|System|Système|Sistema|Sistema
themeLight|Hell|Light|Clair|Claro|Chiaro
themeDark|Dunkel|Dark|Sombre|Oscuro|Scuro
autoOpen|Dokument nach dem Umwandeln öffnen|Open document after converting|Ouvrir le document après la conversion|Abrir el documento tras convertir|Apri il documento dopo la conversione
format|Ausgabeformat|Output format|Format de sortie|Formato de salida|Formato di output
quality|Scan-Auflösung|Scan resolution|Résolution de numérisation|Resolución de escaneo|Risoluzione di scansione
qualityDraft|Entwurf (100 dpi)|Draft (100 dpi)|Brouillon (100 dpi)|Borrador (100 ppp)|Bozza (100 dpi)
qualityStandard|Standard (150 dpi)|Standard (150 dpi)|Standard (150 dpi)|Estándar (150 ppp)|Standard (150 dpi)
qualityHigh|Hoch (220 dpi)|High (220 dpi)|Élevée (220 dpi)|Alta (220 ppp)|Alta (220 dpi)
qualityMax|Maximal (300 dpi)|Maximum (300 dpi)|Maximale (300 dpi)|Máxima (300 ppp)|Massima (300 dpi)
pageFormat|Seitenformat|Page format|Format de page|Formato de página|Formato pagina
pageAuto|Aus der Quelle übernehmen|Take from source|Reprendre de la source|Tomar del original|Riprendi dall’originale
pageManual|Selbst festlegen|Set manually|Définir manuellement|Definir manualmente|Imposta manualmente
orientation|Ausrichtung|Orientation|Orientation|Orientación|Orientamento
portrait|Hochformat|Portrait|Portrait|Vertical|Verticale
landscape|Querformat|Landscape|Paysage|Horizontal|Orizzontale
saveNext|Neben der Originaldatei speichern|Save next to the original file|Enregistrer à côté du fichier d’origine|Guardar junto al archivo original|Salva accanto al file originale
saveNextOn|Speichert ohne Rückfrage. Vorhandene Dateien bleiben erhalten.|Saves without asking. Existing files are kept.|Enregistre sans demander. Les fichiers existants sont conservés.|Guarda sin preguntar. Los archivos existentes se conservan.|Salva senza chiedere. I file esistenti vengono mantenuti.
saveNextOff|Fragt jedes Mal nach dem Speicherort.|Asks for the location every time.|Demande l’emplacement à chaque fois.|Pregunta la ubicación cada vez.|Chiede ogni volta la posizione.
ocrLanguages|Texterkennung: Sprachen|Text recognition: languages|Reconnaissance : langues|Reconocimiento: idiomas|Riconoscimento: lingue
downloadHint|„Laden“ holt das Sprachpaket einmalig von GitHub. Danach läuft es offline.|“Download” fetches the language pack once from GitHub. After that it works offline.|« Télécharger » récupère une fois le pack sur GitHub. Il fonctionne ensuite hors ligne.|«Descargar» obtiene el paquete una vez desde GitHub. Después funciona sin conexión.|«Scarica» prende il pacchetto una volta da GitHub. Poi funziona offline.
load|Laden|Download|Télécharger|Descargar|Scarica
loading|Lädt …|Loading …|Chargement …|Cargando …|Caricamento …
downloadFailed|Download fehlgeschlagen.|Download failed.|Échec du téléchargement.|Error de descarga.|Download non riuscito.
template|Word-Vorlage|Word template|Modèle Word|Plantilla de Word|Modello Word
noTemplate|Keine Vorlage|No template|Aucun modèle|Sin plantilla|Nessun modello
templateHint|Nur für DOCX. Die Formatvorlagen der Datei bestimmen dann das Aussehen.|DOCX only. The file’s styles then determine the look.|DOCX uniquement. Les styles du fichier définissent alors l’apparence.|Solo DOCX. Los estilos del archivo definen entonces el aspecto.|Solo DOCX. Gli stili del file determinano l’aspetto.
choose|Wählen|Choose|Choisir|Elegir|Scegli
remove|Entfernen|Remove|Retirer|Quitar|Rimuovi
save|Speichern|Save|Enregistrer|Guardar|Salva
typography|Schriften|Fonts|Polices|Fuentes|Caratteri
presetSans|Serifenlos|Sans-serif|Sans empattement|Sin serifa|Senza grazie
presetSerif|Serif|Serif|Avec empattement|Con serifa|Con grazie
font|Schrift|Font|Police|Fuente|Carattere
size|Größe|Size|Taille|Tamaño|Dimensione
bold|Fett|Bold|Gras|Negrita|Grassetto
level_h1|H1|H1|H1|H1|H1
level_h2|H2|H2|H2|H2|H2
level_h3|H3|H3|H3|H3|H3
level_h4|H4|H4|H4|H4|H4
level_h5|H5|H5|H5|H5|H5
level_h6|H6|H6|H6|H6|H6
level_body|Fließtext|Body|Corps|Cuerpo|Corpo
level_small|Klein|Small|Petit|Pequeño|Piccolo
lang_deu|Deutsch|German|Allemand|Alemán|Tedesco
lang_eng|Englisch|English|Anglais|Inglés|Inglese
lang_fra|Französisch|French|Français|Francés|Francese
lang_spa|Spanisch|Spanish|Espagnol|Español|Spagnolo
lang_ita|Italienisch|Italian|Italien|Italiano|Italiano
lang_por|Portugiesisch|Portuguese|Portugais|Portugués|Portoghese
lang_nld|Niederländisch|Dutch|Néerlandais|Neerlandés|Olandese
lang_pol|Polnisch|Polish|Polonais|Polaco|Polacco
lang_tur|Türkisch|Turkish|Turc|Turco|Turco
lang_rus|Russisch|Russian|Russe|Ruso|Russo
lang_jpn|Japanisch|Japanese|Japonais|Japonés|Giapponese
lang_chi_sim|Chinesisch (vereinfacht)|Chinese (simplified)|Chinois (simplifié)|Chino (simplificado)|Cinese (semplificato)
tabSupport|Unterstützen|Support|Soutenir|Apoyar|Sostieni
supportTitle|Cnvrtr unterstützen|Support Cnvrtr|Soutenir Cnvrtr|Apoyar Cnvrtr|Sostieni Cnvrtr
supportText|Cnvrtr ist kostenlos und ohne Werbung. Mit einer Spende hilfst Du, es weiterzuentwickeln.|Cnvrtr is free and ad-free. A donation helps keep it going.|Cnvrtr est gratuit et sans publicité. Un don aide à le faire évoluer.|Cnvrtr es gratuito y sin anuncios. Una donación ayuda a seguir desarrollándolo.|Cnvrtr è gratuito e senza pubblicità. Una donazione aiuta a svilupparlo.
donate|Jetzt spenden|Donate now|Faire un don|Donar ahora|Dona ora
codeTitle|Unterstützer-Code|Supporter code|Code de soutien|Código de apoyo|Codice sostenitore
codeHint|Nach einer Spende bekommst Du einen Code per Mail. Er blendet den Hinweis beim Beenden aus und gilt auch für die Mac-App.|After donating you receive a code by email. It hides the reminder on quit and also works for the Mac app.|Après un don, vous recevez un code par e-mail. Il masque le rappel à la fermeture et vaut aussi pour l’app Mac.|Tras donar recibes un código por correo. Oculta el aviso al salir y también sirve para la app de Mac.|Dopo una donazione ricevi un codice via e-mail. Nasconde il promemoria all’uscita e vale anche per l’app Mac.
codePlaceholder|Code einfügen|Paste code|Coller le code|Pegar código|Incolla il codice
activate|Aktivieren|Activate|Activer|Activar|Attiva
codeValid|Danke, %s! Code aktiv.|Thank you, %s! Code active.|Merci, %s ! Code actif.|¡Gracias, %s! Código activo.|Grazie, %s! Codice attivo.
codeInvalid|Dieser Code ist ungültig.|This code is not valid.|Ce code n’est pas valide.|Este código no es válido.|Questo codice non è valido.
quitTitle|Gefällt Dir Cnvrtr?|Enjoying Cnvrtr?|Cnvrtr vous plaît ?|¿Te gusta Cnvrtr?|Ti piace Cnvrtr?
quitText|Cnvrtr ist kostenlos und ohne Werbung. Mit einer Spende hilfst Du, es weiterzuentwickeln. Mit einem Unterstützer-Code verschwindet dieser Hinweis.|Cnvrtr is free and ad-free. A donation helps keep it going. A supporter code hides this reminder.|Cnvrtr est gratuit et sans publicité. Un don aide à le faire évoluer. Un code de soutien masque ce rappel.|Cnvrtr es gratuito y sin anuncios. Una donación ayuda a seguir desarrollándolo. Un código de apoyo oculta este aviso.|Cnvrtr è gratuito e senza pubblicità. Una donazione aiuta a svilupparlo. Un codice sostenitore nasconde questo promemoria.
quitSupport|Unterstützen …|Support …|Soutenir …|Apoyar …|Sostieni …
quitEnterCode|Code eingeben …|Enter code …|Saisir un code …|Introducir código …|Inserisci codice …
quit|Beenden|Quit|Quitter|Salir|Esci
help|Hilfe|Help|Aide|Ayuda|Aiuto
website|Website|Website|Site web|Sitio web|Sito web
sourceCode|Quellcode|Source code|Code source|Código fuente|Codice sorgente
email|E-Mail an adminwerk|Email adminwerk|Écrire à adminwerk|Escribir a adminwerk|Scrivi ad adminwerk
about|Über Cnvrtr|About Cnvrtr|À propos de Cnvrtr|Acerca de Cnvrtr|Informazioni su Cnvrtr
aboutText|Wandelt Bilder und PDFs, auch Scans ohne Textebene, in bearbeitbare Dokumente um. Die Umwandlung läuft vollständig auf diesem Rechner.|Converts images and PDFs, including scans without a text layer, into editable documents. Conversion runs entirely on this computer.|Convertit images et PDF, y compris les numérisations sans couche texte, en documents modifiables. La conversion se fait entièrement sur cet ordinateur.|Convierte imágenes y PDF, incluso escaneos sin capa de texto, en documentos editables. La conversión se hace por completo en este equipo.|Converte immagini e PDF, anche scansioni senza livello di testo, in documenti modificabili. La conversione avviene interamente su questo computer.
components|Verwendete Komponenten|Components used|Composants utilisés|Componentes utilizados|Componenti utilizzati
close|Schließen|Close|Fermer|Cerrar|Chiudi
license|Lizenz|License|Licence|Licencia|Licenza
licenseNote|Freie Software unter der MIT-Lizenz. Die Nutzung erfolgt auf eigenes Risiko, jede Haftung ist ausgeschlossen, soweit das Gesetz es zulässt.|Free software under the MIT License. Use at your own risk; all liability is excluded to the extent permitted by law.|Logiciel libre sous licence MIT. Utilisation à vos risques et périls ; toute responsabilité est exclue dans la mesure permise par la loi.|Software libre bajo la licencia MIT. El uso es bajo su propio riesgo; se excluye toda responsabilidad en la medida en que la ley lo permita.|Software libero con licenza MIT. L'uso è a proprio rischio; ogni responsabilità è esclusa nei limiti consentiti dalla legge.
`;

const STRINGS = { de: {}, en: {}, fr: {}, es: {}, it: {} };
for (const row of STRING_TABLE.trim().split("\n")) {
  const [key, ...values] = row.split("|");
  Object.keys(STRINGS).forEach((language, index) => { STRINGS[language][key] = values[index]; });
}
