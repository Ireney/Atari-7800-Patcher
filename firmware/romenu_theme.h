#ifndef ROMENU_THEME_H
#define ROMENU_THEME_H

/* Shared color source for menu symbols. Future theme loading can replace this
 * provider without changing icon assets or per-menu metadata. */
#define ROMENU_PRIMARY_COLOR 0xE82020u
static unsigned int menu_primary_color(void) { return ROMENU_PRIMARY_COLOR; }

#endif
