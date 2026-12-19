const tour = document.querySelector('#walkthrough');
const opener = document.querySelector('#show-tour');

if (tour.showModal) {
  opener.addEventListener('click', event => {
    event.preventDefault();
    tour.showModal();
    tour.scrollTop = 0;
    tour.querySelector('video').preload = 'metadata';
  });
  tour.querySelector('.close').addEventListener('click', event => {
    event.preventDefault();
    tour.close();
  });
  tour.addEventListener('click', event => {
    if (event.target === tour) tour.close();
  });
  tour.addEventListener('close', () => tour.querySelector('video').pause());
  if (location.hash === '#walkthrough') {
    history.replaceState(null, '', location.pathname + location.search);
    tour.showModal();
  }
}
