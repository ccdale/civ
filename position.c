/*
  Copyright (C) 2026 ccdale
  Created by Copilot on 2026-12-05.

  This program is free software; you can redistribute it and/or modify
  it under the terms of the GNU General Public License as published by
  the Free Software Foundation; version 2 of the License.

  This program is distributed in the hope that it will be useful,
  but WITHOUT ANY WARRANTY; without even the implied warranty of
  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
  GNU General Public License for more details.

  You should have received a copy of the GNU General Public License
  along with this program; if not, write to the Free Software Foundation,
  Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301, USA.
  See README.COPYING (readme.copying) for the full license.
*/

#include <stdio.h>
#include <string.h>
#include <glib/gstdio.h>
#include "qiv.h"

static GPtrArray *position_directories;

static const char *relative_image_path(const char *directory, const char *image)
{
  size_t length = strlen(directory);

  if (strcmp(directory, "/") == 0)
    return image[0] == '/' && image[1] ? image + 1 : NULL;
  if (strncmp(directory, image, length) == 0 &&
      image[length] == '/' && image[length + 1])
    return image + length + 1;
  return NULL;
}

void qiv_position_add_directory(const char *directory)
{
  char *path = g_canonicalize_filename(directory, NULL);
  guint i;

  if (!position_directories)
    position_directories = g_ptr_array_new_with_free_func(g_free);
  for (i = 0; i < position_directories->len; i++) {
    if (strcmp(path, g_ptr_array_index(position_directories, i)) == 0) {
      g_free(path);
      return;
    }
  }
  g_ptr_array_add(position_directories, path);
}

int qiv_position_restore(void)
{
  guint directory_index;

  if (!position_directories || !images)
    return 0;
  for (directory_index = 0; directory_index < position_directories->len;
       directory_index++) {
    const char *directory = g_ptr_array_index(position_directories, directory_index);
    char *filename = g_build_filename(directory, ".civ-position", NULL);
    char *contents = NULL, *saved_image;
    gsize length;
    GError *error = NULL;
    int i;

    if (!g_file_get_contents(filename, &contents, &length, &error)) {
      if (!g_error_matches(error, G_FILE_ERROR, G_FILE_ERROR_NOENT))
        fprintf(stderr, "civ: cannot read %s: %s\n", filename, error->message);
      g_error_free(error);
      g_free(filename);
      continue;
    }

    if (!length || memchr(contents, '\0', length) ||
        g_path_is_absolute(contents)) {
      fprintf(stderr, "civ: invalid image path in %s\n", filename);
      g_free(contents);
      g_free(filename);
      continue;
    }
    saved_image = g_canonicalize_filename(contents, directory);
    g_free(contents);
    if (!relative_image_path(directory, saved_image)) {
      fprintf(stderr, "civ: image path in %s is outside its folder\n", filename);
      g_free(saved_image);
      g_free(filename);
      continue;
    }

    for (i = 0; i < images; i++) {
      char *image = g_canonicalize_filename(image_names[i], NULL);
      int matches = strcmp(saved_image, image) == 0;
      g_free(image);
      if (matches) {
        image_idx = i;
        g_free(saved_image);
        g_free(filename);
        return 1;
      }
    }
    fprintf(stderr, "civ: saved image from %s is not in the image list\n", filename);
    g_free(saved_image);
    g_free(filename);
  }
  return 0;
}

void qiv_position_save(void)
{
  char *image, *parent, *filename;
  const char *directory, *relative_path;
  GError *error = NULL;
  guint i;

  if (image_idx < 0 || image_idx >= images)
    return;
  image = g_canonicalize_filename(image_names[image_idx], NULL);
  parent = g_path_get_dirname(image);
  directory = parent;
  /* Prefer the most specific opened root when roots overlap. */
  if (position_directories) {
    const char *root = NULL;
    for (i = 0; i < position_directories->len; i++) {
      const char *candidate = g_ptr_array_index(position_directories, i);
      if (relative_image_path(candidate, image) &&
          (!root || strlen(candidate) > strlen(root)))
        root = candidate;
    }
    if (root)
      directory = root;
  }
  relative_path = relative_image_path(directory, image);
  filename = g_build_filename(directory, ".civ-position", NULL);
  if (!g_file_set_contents(filename, relative_path, -1, &error)) {
    fprintf(stderr, "civ: cannot save %s: %s\n", filename, error->message);
    g_error_free(error);
  }
  g_free(filename);
  g_free(parent);
  g_free(image);
}
