// SPDX-License-Identifier: AGPL-3.0-or-later
// The menu's stop announcements (src/audio.js), set up beside the game's modules: a file, not an inline module, for the
// page's Content-Security-Policy (#713).
import { initAnnouncementMenu } from './audio.js';
import { getLang, onLangChange } from './i18n.js';

initAnnouncementMenu(getLang, onLangChange);
