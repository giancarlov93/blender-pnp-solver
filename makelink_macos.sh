#!/bin/zsh

# Ottiene il nome dell'utente corrente
current_user=$(whoami)

# Percorso assoluto della cartella 'src' situata nella stessa directory dello script
src_folder="$(cd "$(dirname "$0")"; pwd)/src"
# Ottieni il nome della cartella parent (quella che contiene 'src')
parent_folder_name="$(basename "$(dirname "$src_folder")")"

# Directory base delle versioni di Blender
blender_base="/Users/$current_user/Library/Application Support/Blender"

# Cicla su tutte le versioni trovate
for version_dir in "$blender_base"/*; do
    destination="$version_dir/scripts/addons"
    if [ -d "$destination" ]; then
        if [ -L "$destination/$parent_folder_name" ] || [ -d "$destination/$parent_folder_name" ]; then
            rm -rf "$destination/$parent_folder_name"
        fi
        ln -s "$src_folder" "$destination/$parent_folder_name"
        echo "Symlink creato in $destination/$parent_folder_name."
    else
        echo "La cartella di destinazione non esiste: $destination"
    fi
done

# Mantieni la finestra aperta se eseguito interattivamente
if [[ $- == *i* ]]; then
    read "Premi INVIO per uscire..."