#!/bin/sh
set -eu

data_dir=/staging
media_dir=$data_dir/media
requested_generation=${MEDIA_FIXTURE_RESET_GENERATION:-0}
claim_file=.media-manager-claim.json

is_generation() {
  case "$1" in
    ''|*[!0-9]*) return 1 ;;
  esac
  [ "$1" -ge 0 ]
}

if ! is_generation "$requested_generation"; then
  echo 'MEDIA_FIXTURE_RESET_GENERATION must be a nonnegative integer' >&2
  exit 1
fi

generation_file=
for marker in "$data_dir"/.fixtures-ready-* "$data_dir"/.fixtures-pending-*; do
  if [ ! -e "$marker" ] && [ ! -L "$marker" ]; then
    continue
  fi
  if [ -n "$generation_file" ] || [ -L "$marker" ] || [ ! -f "$marker" ]; then
    echo 'Expected a single regular fixture generation marker' >&2
    exit 1
  fi
  generation_file=$marker
done

if [ -n "$generation_file" ]; then
  marker_name=${generation_file##*/}
  marker_suffix=${marker_name#.fixtures-}
  previous_generation=${marker_suffix#*-}
  if ! is_generation "$previous_generation"; then
    echo 'Fixture generation marker is invalid' >&2
    exit 1
  fi
  case "$marker_name" in
    .fixtures-ready-*)
      if [ "$requested_generation" -le "$previous_generation" ]; then
        exit 0
      fi
      ;;
    .fixtures-pending-*)
      if [ "$requested_generation" -lt "$previous_generation" ]; then
        requested_generation=$previous_generation
      fi
      ;;
  esac
fi

for path in state media media/input media/output \
  media/input/camera media/input/phone media/input/mixed \
  media/output/sorted media/output/export; do
  if [ -L "$data_dir/$path" ]; then
    printf 'Expected a real directory at %s\n' "$data_dir/$path" >&2
    exit 1
  fi
  mkdir -p "$data_dir/$path"
done

scratch_dir=/fixture-scratch/seed
rm -rf -- "$scratch_dir"
trap 'rm -rf -- "$scratch_dir"' EXIT
for path in input/camera/album input/phone/album input/mixed/album input/mixed/video; do
  mkdir -p "$scratch_dir/$path"
done

convert -size 640x480 'gradient:#16324f-#8ecae6' -strip "$scratch_dir/input/camera/album/sky.jpg"
convert -size 480x320 pattern:checkerboard -strip "$scratch_dir/input/camera/album/checkerboard.png"
convert -size 320x480 'gradient:#431259-#f4a261' -strip "$scratch_dir/input/phone/album/sunset.jpg"
convert -size 360x640 pattern:hexagons -strip "$scratch_dir/input/phone/album/hexagons.png"
convert -size 480x480 'radial-gradient:#fefae0-#386641' -strip "$scratch_dir/input/mixed/album/field.jpg"
convert -size 400x280 pattern:circles -strip "$scratch_dir/input/mixed/album/circles.png"
ffmpeg -nostdin -v error -f lavfi -i testsrc2=size=320x180:rate=24 -t 4 \
  -c:v libx264 -threads:v 1 -x264-params cpu-independent=1 -pix_fmt yuv420p -movflags +faststart \
  "$scratch_dir/input/mixed/video/test-card.mp4"

set -- "$scratch_dir"/input/*/album/* "$scratch_dir"/input/mixed/video/*
for fixture do
  destination=$media_dir/${fixture#"$scratch_dir/"}
  parent=${destination%/*}
  if [ ! -d "$parent" ] || [ -L "$parent" ]; then
    if [ -z "$generation_file" ] && { [ -e "$parent" ] || [ -L "$parent" ]; }; then
      printf 'Expected a real directory at %s\n' "$parent" >&2
      exit 1
    fi
    continue
  fi
  if [ -d "$destination" ] && [ ! -L "$destination" ]; then
    if [ -z "$generation_file" ]; then
      printf 'Fixture file path is already a directory at %s\n' "$destination" >&2
      exit 1
    fi
    claim=$(find "$destination" -name "$claim_file" -print -quit)
    if [ -n "$claim" ]; then
      printf 'Cannot restore %s because it contains a Library Claim at %s\n' "$destination" "$claim" >&2
      exit 1
    fi
  fi
done

pending_file=$data_dir/.fixtures-pending-$requested_generation
if [ -n "$generation_file" ]; then
  # Record the reset before deleting files so even a rollback finishes it.
  if [ "$generation_file" != "$pending_file" ]; then
    mv -T -- "$generation_file" "$pending_file"
  fi
  sync -f "$data_dir"
  # GNU find deletes bottom-up. A claim keeps its directory and ancestors nonempty.
  find "$media_dir/input/camera" "$media_dir/input/phone" "$media_dir/input/mixed" \
    "$media_dir/output/sorted" "$media_dir/output/export" \
    -mindepth 1 ! -name "$claim_file" \( ! -type d -o -empty \) -delete
fi

copy_file=$data_dir/.fixture-copy
rm -f -- "$copy_file"
for fixture do
  destination=$media_dir/${fixture#"$scratch_dir/"}
  mkdir -p "${destination%/*}"
  if [ ! -e "$destination" ] && [ ! -L "$destination" ]; then
    cp -- "$fixture" "$copy_file"
    mv -T -- "$copy_file" "$destination"
  fi
done

ready_file=$data_dir/.fixtures-ready-$requested_generation
sync -f "$data_dir"
if [ -n "$generation_file" ]; then
  mv -T -- "$pending_file" "$ready_file"
else
  touch -- "$ready_file"
fi
sync -f "$data_dir"
