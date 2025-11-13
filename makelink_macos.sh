#!/bin/zsh

# Ottiene il nome dell'utente corrente
current_user=$(whoami)

# Percorso assoluto della cartella 'src' situata nella stessa directory dello script
src_folder="$(cd "$(dirname "$0")"; pwd)/src"
# Ottieni il nome della cartella parent (quella che contiene 'src')
parent_folder_name="$(basename "$(dirname "$src_folder")" | tr '-' '_')"

# Directory base delle versioni di Blender
blender_base="/Users/$current_user/Library/Application Support/Blender"

# Cicla su tutte le versioni trovate
for version_dir in "$blender_base"/*; do
    destination="$version_dir/scripts/addons"
    mkdir -p "$destination"
    if [ -L "$destination/$parent_folder_name" ] || [ -d "$destination/$parent_folder_name" ]; then
        rm -rf "$destination/$parent_folder_name"
    fi
    ln -s "$(realpath "$src_folder")" "$destination/$parent_folder_name"
    echo "Symlink creato in $destination/$parent_folder_name."
done

# Mantieni la finestra aperta se eseguito interattivamente
if [[ $- == *i* ]]; then
    read -p "Premi INVIO per uscire..." dummy
fi
