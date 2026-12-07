// Cache DOM elements
var frontpageHeader = document.querySelector("#frontpage header");
var mobileNav = document.querySelector("#main-navigation .mobile");
var desktopNav = document.querySelector("#main-navigation .desktop");

// Handle scroll for frontpage header
var FADE = 100;
var MIN_ALPHA = 0.7; // header opacity over the hero (front page), agreed design value
var MAX_ALPHA = 1;   // header opacity after scrolling past the hero

var lastP = null;
var headerRgb = null; // target color read from CSS (--header-rgb), e.g. [10, 38, 26]

function updateHeader() {
    if (!frontpageHeader) return;
    if (!headerRgb) {
        headerRgb = getComputedStyle(frontpageHeader)
            .getPropertyValue('--header-rgb').split(',').map(Number);
    }
    var y = window.pageYOffset || document.documentElement.scrollTop;
    var start = window.innerHeight - frontpageHeader.offsetHeight;
    var p = Math.min(Math.max((y - start) / FADE, 0), 1);
    if (p === lastP) return;
    lastP = p;
    // p = 0: black at MIN_ALPHA, p = 1: header green at MAX_ALPHA
    var alpha = MIN_ALPHA + (MAX_ALPHA - MIN_ALPHA) * p;
    var rgb = headerRgb.map(function(c) { return Math.round(c * p); });
    frontpageHeader.style.setProperty('--header-bg',
        'rgba(' + rgb.join(', ') + ', ' + alpha.toFixed(3) + ')');
}

window.addEventListener('scroll', updateHeader, { passive: true });
window.addEventListener('resize', updateHeader);

// Scroll hint (.scroll-hint in index.html / _frontpage.scss): fade out linearly
// with scroll position. Opacity 1 at the top, 0 once the faded top edge of
// #content (mask-image in _frontpage.scss) has fully passed the arrow.
// Scroll-linked on purpose, not a CSS transition: prefers-reduced-motion
// disables transitions, which made the arrow pop out instead of fading.
var scrollHint = document.querySelector(".scroll-hint");
var frontContent = document.querySelector("#frontpage #content");
var CONTENT_FADE = 100; // px; must match the mask gradient height on #content in _frontpage.scss
var lastHintOpacity = null;

function updateScrollHint() {
    if (!scrollHint || !frontContent) return;
    // offsetTop ignores scroll and the bounce transform, so the range is stable
    var end = frontContent.offsetTop + CONTENT_FADE - scrollHint.offsetTop;
    var y = window.pageYOffset || document.documentElement.scrollTop;
    var opacity = Math.min(Math.max(1 - y / end, 0), 1);
    if (opacity === lastHintOpacity) return;
    lastHintOpacity = opacity;
    scrollHint.style.opacity = opacity.toFixed(3);
    scrollHint.classList.toggle('is-hidden', opacity === 0);
}

window.addEventListener('scroll', updateScrollHint, { passive: true });
window.addEventListener('resize', updateScrollHint);


// Initialize elements on DOMContentLoaded
document.addEventListener('DOMContentLoaded', function() {
    // Mobile menu (styles: _navigation.scss)
    // Open: add .is-open (CSS wipe animation) and set max-height to the real height.
    // Close on: toggle button, link inside the menu, pointer outside the nav, Escape.
    // aria-expanded on the button must always mirror the state.
    var navToggle = document.querySelector("#main-navigation .nav-toggle");
    var nav = document.getElementById("main-navigation");

    function isMobile() {
        return mobileNav && getComputedStyle(mobileNav).display !== 'none';
    }

    function isOpen() {
        return desktopNav && desktopNav.classList.contains('is-open');
    }

    function setMenu(open) {
        if (!desktopNav) return;
        desktopNav.classList.toggle('is-open', open);
        if (open) {
            // cap the height so the menu stays scrollable on short screens
            var room = window.innerHeight - desktopNav.getBoundingClientRect().top;
            desktopNav.style.maxHeight = Math.min(desktopNav.scrollHeight, room) + 'px';
        } else {
            desktopNav.style.maxHeight = '';
        }
        if (navToggle) navToggle.setAttribute('aria-expanded', open);
    }

    if (navToggle) {
        navToggle.addEventListener('click', function() {
            setMenu(!isOpen());
        });
    }

    if (desktopNav) {
        desktopNav.addEventListener('click', function(e) {
            if (isMobile() && e.target.closest('a')) setMenu(false);
        });
    }

    // pointerdown instead of click: iOS Safari does not reliably dispatch
    // click events on non-interactive elements to the document.
    document.addEventListener('pointerdown', function(e) {
        if (isOpen() && nav && !nav.contains(e.target)) setMenu(false);
    });

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape' && isOpen()) {
            setMenu(false);
            if (navToggle) navToggle.focus();
        }
    });

    updateHeader();
    updateScrollHint();


    // Image credit toggle: each button controls its own sibling text
    // (previously only the first one on the page worked). aria-expanded
    // reports the state to screen readers.
    document.querySelectorAll(".image-attribution-button").forEach(function(button) {
        var inner = button.parentElement.querySelector(".image-attribution-inner");
        if (!inner) return;
        button.addEventListener('click', function() {
            var open = inner.style.display !== 'block';
            inner.style.display = open ? 'block' : 'none';
            button.setAttribute('aria-expanded', open);
        });
    });
});
