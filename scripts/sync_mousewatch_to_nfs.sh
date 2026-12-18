#!/bin/bash
# Sync Mac mini mousewatch scratch to Jetson's NFS mount (thunder's nextcloud)
# This allows both machines to access the same data

set -e

LOCAL_DIR="$HOME/.hermes/cache/scratch/mousewatch"
JETSON="arahmed@jetson.local"
REMOTE_DIR="/mnt/thunder/nextcloud/mousewatch"

echo "Syncing local mousewatch scratch to Jetson's NFS mount..."

# Ensure remote directory exists
ssh "$JETSON" "mkdir -p $REMOTE_DIR && chmod 777 $REMOTE_DIR"

# Sync using rsync (preferred) or tar fallback
if command -v rsync &> /dev/null; then
    rsync -avz --delete "$LOCAL_DIR/" "$JETSON:$REMOTE_DIR/"
else
    # Fallback: tar and pipe over SSH
    echo "rsync not available, using tar+ssh..."
    tar -czf - -C "$LOCAL_DIR" . | ssh "$JETSON" "tar -xzf - -C '$REMOTE_DIR'"
fi

echo "Sync complete. Both Mac mini and Jetson can access at $REMOTE_DIR"